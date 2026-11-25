import tkinter as tk
from unittest.mock import MagicMock

import pandas as pd
import pytest

import logic

try:
    import ui
except tk.TclError as exc:
    pytest.skip(
        f"GUI display not available for Tkinter tests: {exc}",
        allow_module_level=True,
    )


@pytest.fixture(autouse=True)
def reset_ui_and_logic():
    """Keeps ui.app hidden and resets shared state cleanly between tests."""
    ui.app.withdraw()
    logic.raw_df = None
    logic.current_df = None
    logic.audit_log = []
    logic.current_filename = ""

    ui.current_fig = None
    ui.current_canvas = None
    ui.clear_workspace()
    ui.update_status()
    ui.app.update_idletasks()
    yield

    ui.clear_workspace()
    ui.current_fig = None
    ui.current_canvas = None


@pytest.fixture
def mock_popup(monkeypatch):
    """Replaces blocking modal popups with a mock."""
    mock = MagicMock(return_value=True)
    monkeypatch.setattr(ui, "show_popup", mock)
    return mock


def set_test_data(df, filename=""):
    logic.raw_df = df.copy(deep=True)
    logic.current_df = df.copy(deep=True)
    logic.current_filename = filename
    logic.audit_log = []
    ui.update_status()


def write_sample_csv(path):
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


def test_initial_state_and_requires_data(mock_popup):
    assert not logic.is_data_loaded()
    assert ui.status_label.cget("text") == "No dataset loaded."

    ui.show_preview_view()
    ui.show_missing_view()
    ui.reset_data()
    ui.export_csv()

    assert mock_popup.call_count == 4
    for call in mock_popup.call_args_list:
        assert call.kwargs["title"] == "No Data"


def test_load_csv_error_does_not_crash_and_controls_refresh(
    mock_popup, monkeypatch, tmp_path
):
    # Cancel file dialog -> no popup, still no dataset loaded
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: "")
    ui.load_csv()
    assert not logic.is_data_loaded()
    mock_popup.assert_not_called()

    # Empty CSV -> shows Load Error popup, app stays alive
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("a,b\n", encoding="utf-8")
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: str(empty_csv))
    ui.load_csv()

    assert not logic.is_data_loaded()
    mock_popup.assert_called_once()
    assert mock_popup.call_args.kwargs["title"] == "Load Error"

    # Valid CSV #1 -> loads and updates status bar
    csv1 = write_sample_csv(tmp_path / "first.csv")
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: str(csv1))
    ui.load_csv()

    assert logic.is_data_loaded()
    status = ui.status_label.cget("text")
    assert "first.csv" in status
    assert "Rows: 7" in status
    assert "Cols: 5" in status

    ui.show_visualizations_view()
    assert list(ui.viz_x_menu.cget("values")) == [
        "id",
        "region",
        "score",
        "const_col",
        "score_dup",
    ]

    # Valid CSV #2 (semicolon) -> dynamic column dropdowns refresh to new schema
    csv2 = tmp_path / "second.csv"
    csv2.write_text("city;temp\nOpole;15.5\nKrakow;14.0\n", encoding="utf-8")
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: str(csv2))
    ui.load_csv()

    assert "second.csv" in ui.status_label.cget("text")
    ui.show_visualizations_view()
    assert list(ui.viz_x_menu.cget("values")) == ["city", "temp"]


def test_missing_data_duplicates_and_reset_via_ui(mock_popup, monkeypatch, tmp_path):
    csv_file = write_sample_csv(tmp_path / "data.csv")
    monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **_: str(csv_file))
    ui.load_csv()

    # Missing data cleanup
    ui.show_missing_view()
    ui.missing_strategy.set("Fill numeric with Mean / text with 'unknown'")
    ui.apply_missing_cleanup()

    assert logic.get_summary()["missing"] == 0
    assert "Missing Cells: 0" in ui.status_label.cget("text")
    assert mock_popup.call_args.kwargs["title"] == "Missing Data Cleanup"

    # Duplicates cleanup (rows + columns)
    ui.show_duplicates_view()
    ui.apply_drop_dup_rows()
    assert logic.get_summary()["duplicates"] == 0
    assert len(logic.current_df) == 6

    ui.apply_drop_dup_cols()
    assert "score_dup" not in logic.current_df.columns

    # Reset restores original 7 rows and 5 columns
    ui.reset_data()
    assert logic.current_df.shape == (7, 5)
    assert "Rows: 7" in ui.status_label.cget("text")


def test_ranges_and_outliers_ui_validation_and_actions(mock_popup):
    df = pd.DataFrame(
        {
            "score": [10.0] * 10 + [12.0] * 10 + [500.0],
            "region": ["central"] * 12 + ["north"] * 8 + ["east"],
        }
    )
    set_test_data(df, filename="outliers.csv")

    ui.show_ranges_outliers_view(selected_col="score")

    # Invalid range (min > max) triggers Invalid Range popup
    ui.min_entry.insert(0, "100")
    ui.max_entry.insert(0, "10")
    ui.apply_range()
    mock_popup.assert_called_once()
    assert mock_popup.call_args.kwargs["title"] == "Invalid Range"

    # Valid range clip
    mock_popup.reset_mock()
    ui.min_entry.delete(0, "end")
    ui.max_entry.delete(0, "end")
    ui.min_entry.insert(0, "0")
    ui.max_entry.insert(0, "20")
    ui.range_mode.set("Collapse: Clip to range")
    ui.apply_range()
    assert logic.current_df["score"].max() == 20.0
    assert mock_popup.call_args.kwargs["title"] == "Range Updated"

    # Outlier manual action on text column: empty value rejected, valid value applied
    mock_popup.reset_mock()
    ui.show_ranges_outliers_view(selected_col="region")
    ui.outlier_action.set("Set to manual value")
    ui.manual_outlier_entry.delete(0, "end")
    ui.apply_outlier_action()
    mock_popup.assert_called_once()
    assert mock_popup.call_args.kwargs["title"] == "Invalid Input"

    mock_popup.reset_mock()
    ui.manual_outlier_entry.insert(0, "west")
    ui.apply_outlier_action()
    assert "east" not in logic.current_df["region"].values
    assert "west" in logic.current_df["region"].values
    assert mock_popup.call_args.kwargs["title"] == "Outliers Handled"


def test_visualizations_blocking_and_canvas_replacement(mock_popup):
    df = pd.DataFrame(
        {
            "x": [1.0, 2.0, 3.0, 4.0],
            "y": [2.0, 4.0, 6.0, 8.0],
            "const_num": [5.0, 5.0, 5.0, 5.0],
            "text_col": ["a", "b", "c", "d"],
        }
    )
    set_test_data(df, filename="viz.csv")
    ui.show_visualizations_view()

    # Non-numeric column blocked on Histogram
    ui.chart_type_menu.set("Histogram")
    ui.viz_x_menu.set("text_col")
    ui.update_suggested_title()
    assert ui.viz_title_entry.get() == "Distribution of text_col"

    ui.render_chart()
    mock_popup.assert_called_once()
    assert mock_popup.call_args.kwargs["title"] == "Cannot Create Chart"
    assert ui.current_fig is None

    # Constant numeric column blocked on Histogram
    mock_popup.reset_mock()
    ui.viz_x_menu.set("const_num")
    ui.render_chart()
    mock_popup.assert_called_once()
    assert mock_popup.call_args.kwargs["title"] == "Cannot Create Chart"
    assert ui.current_fig is None

    # Valid Histogram embeds canvas
    mock_popup.reset_mock()
    ui.viz_x_menu.set("x")
    ui.update_suggested_title()
    ui.render_chart()
    assert ui.current_fig is not None
    assert ui.current_canvas is not None
    first_widget = ui.current_canvas.get_tk_widget()
    assert first_widget.winfo_exists()

    # Generating a second chart (Scatter Plot) cleanly destroys the previous canvas widget
    ui.chart_type_menu.set("Scatter Plot")
    ui.viz_x_menu.set("x")
    ui.viz_y_menu.set("y")
    ui.update_suggested_title()
    assert ui.viz_title_entry.get() == "x vs y"

    ui.render_chart()
    assert not first_widget.winfo_exists()
    assert ui.current_canvas.get_tk_widget().winfo_exists()


def test_ui_exports_csv_chart_and_audit_log(mock_popup, monkeypatch, tmp_path):
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "cat": ["A", "A", "B", "B"]})
    set_test_data(df, filename="export_test.csv")

    # 1. Export chart before generating -> No Chart popup
    ui.show_visualizations_view()
    ui.export_chart()
    mock_popup.assert_called_once()
    assert mock_popup.call_args.kwargs["title"] == "No Chart"

    # 2. Generate chart and export as PNG
    ui.chart_type_menu.set("Histogram")
    ui.viz_x_menu.set("x")
    ui.render_chart()

    png_out = tmp_path / "hist.png"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **_: str(png_out))
    ui.export_chart()
    assert png_out.exists()
    assert png_out.read_bytes().startswith(b"\x89PNG")

    # 3. Export CSV with semicolon separator
    ui.csv_sep_selector.set(";")
    csv_out = tmp_path / "cleaned.csv"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **_: str(csv_out))
    ui.export_csv()
    assert ";" in csv_out.read_text(encoding="utf-8")

    # 4. Export Audit Log as Markdown before reloading CSV (reloading resets audit_log)
    ui.show_audit_view()
    md_out = tmp_path / "audit.md"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **_: str(md_out))
    ui.export_audit_log()
    md_content = md_out.read_text(encoding="utf-8")
    assert "# Data Quality & Cleaning Audit Report" in md_content
    assert "Exported cleaned CSV" in md_content

    # Verify exported CSV reloads cleanly
    logic.load_csv_file(csv_out)
    assert logic.current_df.equals(df)

    # 5. Write failure shows Export Error popup instead of crashing
    mock_popup.reset_mock()
    bad_path = tmp_path / "nonexistent_dir" / "fail.csv"
    monkeypatch.setattr(ui.filedialog, "asksaveasfilename", lambda **_: str(bad_path))
    ui.export_csv()
    mock_popup.assert_called_once()
    assert mock_popup.call_args.kwargs["title"] == "Export Error"