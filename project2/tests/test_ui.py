import tkinter as tk
from unittest.mock import MagicMock

import pandas as pd
import pytest

import ui
from logic import DataSession


@pytest.fixture
def app():
    """Creates a hidden DataStudioApp instance and tears it down cleanly."""
    try:
        instance = ui.DataStudioApp()
    except tk.TclError as exc:
        pytest.skip(f"GUI display not available for Tkinter tests: {exc}")

    instance.withdraw()
    instance.update_idletasks()
    yield instance

    try:
        for after_id in instance.tk.call("after", "info"):
            instance.after_cancel(after_id)
    except tk.TclError:
        pass
    try:
        instance.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def mock_dialogs(monkeypatch):
    """Replaces blocking Tkinter messageboxes with mocks."""
    mocks = {
        "info": MagicMock(),
        "warning": MagicMock(),
        "error": MagicMock(),
    }
    monkeypatch.setattr(ui.messagebox, "showinfo", mocks["info"])
    monkeypatch.setattr(ui.messagebox, "showwarning", mocks["warning"])
    monkeypatch.setattr(ui.messagebox, "showerror", mocks["error"])
    return mocks


def _write_sample_csv(path):
    content = (
        "id,region,score,const_col,score_dup\n"
        "1,central,10,5,10\n"
        "1,central,10,5,10\n"
        "2,central,12,5,12\n"
        "3,north,11,5,11\n"
        "4,north,13,5,13\n"
        "5,central,,5,\n"
        "6,north,500,5,500\n"
    )
    path.write_text(content, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 1. Startup & Guardrails Without Loaded Data
# ---------------------------------------------------------------------------

def test_initial_state_and_requires_session(app, mock_dialogs):
    assert app.session is None
    assert app.status_label.cget("text") == "No dataset loaded."

    app.show_preview_view()
    app.show_missing_view()
    app.reset_data()
    app.export_csv()

    assert mock_dialogs["warning"].call_count == 4
    mock_dialogs["error"].assert_not_called()


# ---------------------------------------------------------------------------
# 2. Loading Valid / Invalid CSV & Dynamic Control Refresh
# ---------------------------------------------------------------------------

def test_load_csv_error_does_not_crash_and_controls_refresh(app, mock_dialogs, monkeypatch, tmp_path):
    # Cancel file dialog -> no error, still no session
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: "")
    app.load_csv()
    assert app.session is None
    mock_dialogs["error"].assert_not_called()

    # Empty CSV -> shows error dialog, app stays alive
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("a,b\n", encoding="utf-8")
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: str(empty_csv))
    app.load_csv()

    assert app.session is None
    mock_dialogs["error"].assert_called_once()
    assert "Load Error" in mock_dialogs["error"].call_args[0][0]

    # Valid CSV #1 -> loads and updates status bar
    csv1 = _write_sample_csv(tmp_path / "first.csv")
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: str(csv1))
    app.load_csv()

    assert app.session is not None
    status = app.status_label.cget("text")
    assert "first.csv" in status
    assert "Rows: 7" in status
    assert "Cols: 5" in status

    app.show_visualizations_view()
    assert list(app.viz_x_menu.cget("values")) == ["id", "region", "score", "const_col", "score_dup"]

    # Valid CSV #2 (semicolon) -> dynamic column dropdowns refresh to new schema
    csv2 = tmp_path / "second.csv"
    csv2.write_text("city;temp\nOpole;15.5\nKrakow;14.0\n", encoding="utf-8")
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: str(csv2))
    app.load_csv()

    assert "second.csv" in app.status_label.cget("text")
    app.show_visualizations_view()
    assert list(app.viz_x_menu.cget("values")) == ["city", "temp"]


# ---------------------------------------------------------------------------
# 3. Missing Data, Duplicates & Reset Flow via GUI
# ---------------------------------------------------------------------------

def test_missing_data_duplicates_and_reset_via_ui(app, mock_dialogs, monkeypatch, tmp_path):
    csv_file = _write_sample_csv(tmp_path / "data.csv")
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: str(csv_file))
    app.load_csv()

    # Missing data cleanup
    app.show_missing_view()
    app.missing_strategy.set("Fill numeric with Mean / text with 'unknown'")
    app._apply_missing_cleanup()

    assert app.session.get_summary()["missing"] == 0
    assert "Missing Cells: 0" in app.status_label.cget("text")
    mock_dialogs["info"].assert_called()

    # Duplicates cleanup (rows + columns)
    app.show_duplicates_view()
    app._apply_drop_dup_rows()
    assert app.session.get_summary()["duplicates"] == 0
    assert len(app.session.current) == 6

    app._apply_drop_dup_cols()
    assert "score_dup" not in app.session.current.columns

    # Reset restores original 7 rows and 5 columns
    app.reset_data()
    assert app.session.current.shape == (7, 5)
    assert "Rows: 7" in app.status_label.cget("text")


# ---------------------------------------------------------------------------
# 4. Ranges & Outliers UI Validation & Actions
# ---------------------------------------------------------------------------

def test_ranges_and_outliers_ui_validation_and_actions(app, mock_dialogs):
    df = pd.DataFrame({
        "score": [10.0] * 10 + [12.0] * 10 + [500.0],
        "region": ["central"] * 12 + ["north"] * 8 + ["east"],
    })
    app.session = DataSession(raw=df, filename="outliers.csv")

    app.show_ranges_outliers_view(selected_col="score")

    # Invalid range (min > max) triggers error messagebox
    app.min_entry.insert(0, "100")
    app.max_entry.insert(0, "10")
    app._apply_range()
    mock_dialogs["error"].assert_called_once()
    assert mock_dialogs["error"].call_args[0][0] == "Invalid Range"

    # Valid range clip
    mock_dialogs["error"].reset_mock()
    app.min_entry.delete(0, "end")
    app.max_entry.delete(0, "end")
    app.min_entry.insert(0, "0")
    app.max_entry.insert(0, "20")
    app.range_mode.set("Collapse: Clip to range")
    app._apply_range()
    assert app.session.current["score"].max() == 20.0
    mock_dialogs["error"].assert_not_called()

    # Outlier manual action on text column: empty value rejected, valid value applied
    app.show_ranges_outliers_view(selected_col="region")
    app.outlier_action.set("Set to manual value")
    app.manual_outlier_entry.delete(0, "end")
    app._apply_outlier_action()
    mock_dialogs["error"].assert_called_once()

    app.manual_outlier_entry.insert(0, "west")
    app._apply_outlier_action()
    assert "east" not in app.session.current["region"].values
    assert "west" in app.session.current["region"].values


# ---------------------------------------------------------------------------
# 5. Visualizations: Blocking Invalid Charts & Replacing Embedded Canvas
# ---------------------------------------------------------------------------

def test_visualizations_blocking_and_canvas_replacement(app, mock_dialogs):
    df = pd.DataFrame({
        "x": [1.0, 2.0, 3.0, 4.0],
        "y": [2.0, 4.0, 6.0, 8.0],
        "const_num": [5.0, 5.0, 5.0, 5.0],
        "text_col": ["a", "b", "c", "d"],
    })
    app.session = DataSession(raw=df, filename="viz.csv")
    app.show_visualizations_view()

    # Non-numeric column blocked on Histogram
    app.chart_type_menu.set("Histogram")
    app.viz_x_menu.set("text_col")
    app._update_suggested_title()
    assert app.viz_title_entry.get() == "Distribution of text_col"

    app._render_chart()
    mock_dialogs["error"].assert_called_once()
    assert mock_dialogs["error"].call_args[0][0] == "Cannot Create Chart"
    assert app.current_fig is None

    # Constant numeric column blocked on Histogram
    mock_dialogs["error"].reset_mock()
    app.viz_x_menu.set("const_num")
    app._render_chart()
    mock_dialogs["error"].assert_called_once()
    assert app.current_fig is None

    # Valid Histogram embeds canvas
    mock_dialogs["error"].reset_mock()
    app.viz_x_menu.set("x")
    app._update_suggested_title()
    app._render_chart()
    assert app.current_fig is not None
    assert app.current_canvas is not None
    first_widget = app.current_canvas.get_tk_widget()
    assert first_widget.winfo_exists()

    # Generating a second chart (Scatter Plot) cleanly destroys the previous canvas widget
    app.chart_type_menu.set("Scatter Plot")
    app.viz_x_menu.set("x")
    app.viz_y_menu.set("y")
    app._update_suggested_title()
    assert app.viz_title_entry.get() == "x vs y"

    app._render_chart()
    assert not first_widget.winfo_exists()
    assert app.current_canvas.get_tk_widget().winfo_exists()


# ---------------------------------------------------------------------------
# 6. UI Exports (CSV, Chart PNG/PDF, Audit Log .md) & Write Error Handling
# ---------------------------------------------------------------------------

def test_ui_exports_csv_chart_and_audit_log(app, mock_dialogs, monkeypatch, tmp_path):
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "cat": ["A", "A", "B", "B"]})
    app.session = DataSession(raw=df, filename="export_test.csv")

    # 1) Export chart before generating -> warning
    app.show_visualizations_view()
    app._export_chart()
    mock_dialogs["warning"].assert_called_once()

    # 2) Generate chart and export as PNG
    app.chart_type_menu.set("Histogram")
    app.viz_x_menu.set("x")
    app._render_chart()

    png_out = tmp_path / "hist.png"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **_: str(png_out))
    app._export_chart()
    assert png_out.exists()
    assert png_out.read_bytes().startswith(b"\x89PNG")

    # 3) Export CSV with semicolon separator and verify reload
    app.csv_sep_selector.set(";")
    csv_out = tmp_path / "cleaned.csv"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **_: str(csv_out))
    app.export_csv()
    assert ";" in csv_out.read_text(encoding="utf-8")
    reloaded = DataSession.from_csv(csv_out)
    assert reloaded.current.equals(df)

    # 4) Export Audit Log as Markdown
    app.show_audit_view()
    md_out = tmp_path / "audit.md"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **_: str(md_out))
    app._export_audit_log()
    md_content = md_out.read_text(encoding="utf-8")
    assert "# Data Quality & Cleaning Audit Report" in md_content
    assert "Exported cleaned CSV" in md_content

    # 5) Write failure shows error dialog instead of crashing
    bad_path = tmp_path / "nonexistent_dir" / "fail.csv"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **_: str(bad_path))
    app.export_csv()
    mock_dialogs["error"].assert_called_once()
    assert mock_dialogs["error"].call_args[0][0] == "Export Error"