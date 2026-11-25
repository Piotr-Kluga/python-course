import pandas as pd
import pytest
from matplotlib.figure import Figure

from logic import DataSession, create_figure, export_figure, suggest_plot_title


# ---------------------------------------------------------------------------
# 1. CSV Loading (comma, semicolon, latin1 fallback, empty file)
# ---------------------------------------------------------------------------

def test_from_csv_comma_and_semicolon(tmp_path):
    comma_file = tmp_path / "comma.csv"
    comma_file.write_text("id,name,score\n1,Alice,10.5\n2,Bob,20.0\n", encoding="utf-8")

    semi_file = tmp_path / "semicolon.csv"
    semi_file.write_text("id;name;score\n1;Alice;10.5\n2;Bob;20.0\n", encoding="utf-8")

    s_comma = DataSession.from_csv(comma_file)
    s_semi = DataSession.from_csv(semi_file)

    assert s_comma.current.shape == (2, 3)
    assert s_semi.current.shape == (2, 3)
    assert list(s_comma.current.columns) == ["id", "name", "score"]
    assert list(s_semi.current.columns) == ["id", "name", "score"]
    assert s_comma.filename == "comma.csv"
    assert any("Loaded 'comma.csv'" in log for log in s_comma.audit_log)


def test_from_csv_latin1_and_empty_error(tmp_path):
    latin1_file = tmp_path / "latin1.csv"
    latin1_file.write_bytes("id,city\n1,café\n".encode("latin1"))

    session = DataSession.from_csv(latin1_file)
    assert session.current.loc[0, "city"] == "café"

    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("id,city\n", encoding="utf-8")

    with pytest.raises(ValueError, match="no records"):
        DataSession.from_csv(empty_file)


# ---------------------------------------------------------------------------
# 2. Data Profile, Summary & Reset
# ---------------------------------------------------------------------------

def test_profile_summary_and_descriptive_stats():
    df = pd.DataFrame({
        "age": [20.0, 30.0, None, 20.0],
        "city": ["Opole", "Warsaw", None, "Opole"],
    })
    session = DataSession(raw=df, filename="sample.csv")

    summary = session.get_summary()
    assert summary == {"rows": 4, "cols": 2, "missing": 2, "duplicates": 1}

    profile = session.get_column_profile().set_index("Column")
    assert profile.loc["age", "Non-Null"] == 3
    assert profile.loc["age", "Missing"] == 1
    assert profile.loc["age", "Missing %"] == "25.0%"
    assert profile.loc["age", "Unique"] == 2

    stats = session.get_descriptive_stats()
    assert "Statistic" in stats.columns
    assert "mean" in stats["Statistic"].values


def test_reset_restores_raw_data():
    df = pd.DataFrame({"x": [1.0, None, 3.0], "y": ["a", "b", "c"]})
    session = DataSession(raw=df)

    session.handle_missing_data("drop_any_missing_rows")
    assert len(session.current) == 2
    assert len(session.raw) == 3

    session.reset()
    assert session.current.equals(session.raw)
    assert session.audit_log[-1] == "Reset dataset to raw state."


# ---------------------------------------------------------------------------
# 3. Missing Data (Numeric & Text)
# ---------------------------------------------------------------------------

def test_missing_data_diagnostics_and_cleanup():
    df = pd.DataFrame({
        "num": [10.0, None, 20.0, None],
        "txt": ["ok", None, "good", None],
        "empty_col": [None, None, None, None],
    })
    session = DataSession(raw=df)

    # Before dropping empty_col: rows 1 & 3 are fully empty (3/3 NA),
    # rows 0 & 2 are partially empty (1/3 NA because of empty_col).
    diag = session.get_missing_diagnostics()
    assert diag["fully_empty_cols"] == ["empty_col"]
    assert diag["fully_empty_rows"] == 2
    assert diag["partial_empty_rows"] == 2
    assert "num" in diag["partial_empty_cols"]

    # Drop fully empty column -> rows 0 & 2 now have 0 missing cells
    msg_cols = session.handle_missing_data("drop_empty_cols")
    assert "empty_col" not in session.current.columns
    assert "1 removed" in msg_cols

    diag_after_col_drop = session.get_missing_diagnostics()
    assert diag_after_col_drop["fully_empty_cols"] == []
    assert diag_after_col_drop["fully_empty_rows"] == 2
    assert diag_after_col_drop["partial_empty_rows"] == 0

    # Drop fully empty rows
    msg_rows = session.handle_missing_data("drop_empty_rows")
    assert len(session.current) == 2
    assert "2 removed" in msg_rows

    # Re-test partial missing filling (mean, const, min, max)
    df_partial = pd.DataFrame({
        "num": [10.0, None, 30.0],
        "txt": ["a", "b", None],
    })
    s2 = DataSession(raw=df_partial)
    assert s2.get_missing_diagnostics()["partial_empty_rows"] == 2
    assert s2.get_missing_diagnostics()["fully_empty_rows"] == 0

    msg_mean = s2.handle_missing_data("fill_mean")
    assert "Filled 2 missing cells" in msg_mean
    assert s2.current.loc[1, "num"] == 20.0
    assert s2.current.loc[2, "txt"] == "unknown"
    assert s2.get_before_after_summary()["raw_missing"] == 2
    assert s2.get_before_after_summary()["cur_missing"] == 0

    s2.reset()
    s2.handle_missing_data("fill_const")
    assert s2.current.loc[1, "num"] == 0.0
    assert s2.current.loc[2, "txt"] == "unknown"

    s2.reset()
    s2.handle_missing_data("fill_min")
    assert s2.current.loc[1, "num"] == 10.0

    s2.reset()
    s2.handle_missing_data("fill_max")
    assert s2.current.loc[1, "num"] == 30.0

    # No missing values remaining
    assert s2.handle_missing_data("fill_mean") == "No missing values to clean."

    # Invalid strategy
    s2.reset()
    with pytest.raises(ValueError, match="Unknown missing-data strategy"):
        s2.handle_missing_data("invalid_strategy")


# ---------------------------------------------------------------------------
# 4. Duplicates (Exact Rows Paired & Exact Columns)
# ---------------------------------------------------------------------------

def test_duplicates_detection_pairing_and_removal():
    df = pd.DataFrame({
        "id": [1, 2, 1, 1],
        "name": ["Anna", "Jan", "Anna", "Anna"],
        "score": [10, 20, 99, 10],       # row 0 and row 3 are exact duplicates; row 2 differs in score
        "score_copy": [10, 20, 99, 10],  # exact duplicate column
    })
    session = DataSession(raw=df)

    diag = session.get_duplicate_diagnostics()
    assert diag["extra_dup_rows"] == 1
    assert diag["total_involved_rows"] == 2
    assert diag["dup_cols"] == ["score_copy"]
    # Identical duplicate rows must be paired adjacent to one another
    preview = diag["dup_rows_preview"]
    assert list(preview.iloc[0]) == list(preview.iloc[1])

    removed_rows = session.drop_duplicate_rows()
    assert removed_rows == 1
    assert len(session.current) == 3
    # Partial duplicate (score=99) must NOT be deleted
    assert 99 in session.current["score"].values
    assert len(session.raw) == 4

    dropped_cols = session.drop_duplicate_columns()
    assert dropped_cols == ["score_copy"]
    assert "score_copy" not in session.current.columns


# ---------------------------------------------------------------------------
# 5. Ranges & Outliers (Numeric IQR + Text One-Hot)
# ---------------------------------------------------------------------------

def test_outlier_and_range_detection_does_not_mutate_data():
    regions = ["central"] * 10 + ["north"] * 10 + ["east"]  # 1/21 < 5% -> 'east' is rare
    scores = [10.0] * 10 + [12.0] * 10 + [1000.0]           # 1000.0 is IQR outlier
    df = pd.DataFrame({"region": regions, "score": scores})
    session = DataSession(raw=df)

    # Diagnostic checks detect outliers without changing current data
    assert int(session.iqr_mask("score").sum()) == 1
    assert int(session.text_outlier_mask("region").sum()) == 1

    num_diag = session.get_outlier_diagnostics("score")
    txt_diag = session.get_outlier_diagnostics("region")
    assert num_diag["count"] == 1
    assert txt_diag["count"] == 1
    assert txt_diag["outliers_preview"]["region"].iloc[0] == "east"

    ranges = session.get_all_ranges().set_index("Column")
    assert ranges.loc["region", "Min"] == "central"
    assert ranges.loc["region", "Max"] == "north"
    assert ranges.loc["score", "Outliers"] == 1

    # Verify zero unintended mutations
    assert session.current.equals(session.raw)


def test_apply_range_rules():
    df = pd.DataFrame({
        "val": [0.0, 5.0, 10.0, 50.0],
        "region": ["central", "east", "north", "south"],
    })
    session = DataSession(raw=df)

    # Numeric clip
    assert session.apply_range_rule("val", "2", "10", "clip") == 2
    assert session.current["val"].min() == 2.0
    assert session.current["val"].max() == 10.0

    # Numeric drop
    session.reset()
    assert session.apply_range_rule("val", "0", "10", "drop") == 1
    assert len(session.current) == 3

    # Numeric rescale
    session.reset()
    assert session.apply_range_rule("val", "0", "1", "rescale") == 4
    assert session.current["val"].min() == pytest.approx(0.0)
    assert session.current["val"].max() == pytest.approx(1.0)

    # Text alphabetical clip & drop
    session.reset()
    assert session.apply_range_rule("region", "central", "north", "clip") == 1
    assert session.current.loc[3, "region"] == "north"

    session.reset()
    assert session.apply_range_rule("region", "central", "north", "drop") == 1
    assert "south" not in session.current["region"].values

    # Validation errors
    with pytest.raises(ValueError, match="strictly less"):
        session.apply_range_rule("val", "10", "5", "clip")
    with pytest.raises(ValueError, match="only supported for numeric"):
        session.apply_range_rule("region", "a", "z", "rescale")


def test_handle_outliers():
    regions = ["central"] * 12 + ["north"] * 8 + ["east"]
    scores = [10.0] * 10 + [20.0] * 10 + [500.0]
    df = pd.DataFrame({"region": regions, "score": scores})
    session = DataSession(raw=df)

    # Numeric: to_max
    assert session.handle_outliers("score", "to_max") == 1
    assert session.current["score"].max() == 20.0

    # Numeric: over_max (+5% of span 10 -> 20.5)
    session.reset()
    assert session.handle_outliers("score", "over_max") == 1
    assert session.current.loc[20, "score"] == pytest.approx(20.5)

    # Numeric: to_mean (mean of inliers is 15.0)
    session.reset()
    assert session.handle_outliers("score", "to_mean") == 1
    assert session.current.loc[20, "score"] == pytest.approx(15.0)

    # Numeric: manual
    session.reset()
    assert session.handle_outliers("score", "manual", custom_value="25") == 1
    assert session.current.loc[20, "score"] == 25.0

    # Numeric: delete
    session.reset()
    assert session.handle_outliers("score", "delete") == 1
    assert len(session.current) == 20

    # Text: to_mode & manual
    session.reset()
    assert session.handle_outliers("region", "to_mode") == 1
    assert session.current.loc[20, "region"] == "central"

    session.reset()
    assert session.handle_outliers("region", "manual", custom_value="west") == 1
    assert session.current.loc[20, "region"] == "west"

    # Empty manual value blocked
    session.reset()
    with pytest.raises(ValueError, match="manual replacement value"):
        session.handle_outliers("region", "manual", custom_value="   ")


# ---------------------------------------------------------------------------
# 6. Visualizations & Constant / Non-Numeric Column Blocking
# ---------------------------------------------------------------------------

def test_visualizations_valid_charts_and_titles():
    df = pd.DataFrame({
        "x": [1.0, 2.0, 3.0, 4.0],
        "y": [2.0, 4.0, 6.0, 8.0],
        "cat": ["A", "A", "B", "B"],
    })
    session = DataSession(raw=df)

    assert suggest_plot_title("Histogram", "x") == "Distribution of x"
    assert suggest_plot_title("Scatter Plot", "x", "y") == "x vs y"

    hist_fig = create_figure(session, "Histogram", "x")
    scatter_fig = create_figure(session, "Scatter Plot", "x", "y", title="Custom Scatter")
    box_fig = create_figure(session, "Box Plot", "cat", "y")
    bar_fig = create_figure(session, "Bar Plot", "cat")

    assert all(isinstance(f, Figure) for f in [hist_fig, scatter_fig, box_fig, bar_fig])
    assert "Pearson r = 1.000" in scatter_fig.axes[0].get_title()
    assert "Custom Scatter" in scatter_fig.axes[0].get_title()


def test_visualizations_blocked_for_constant_or_non_numeric():
    df = pd.DataFrame({
        "const_num": [5.0, 5.0, 5.0, 5.0],
        "text_col": ["a", "b", "c", "d"],
        "valid_num": [1.0, 2.0, 3.0, 4.0],
    })
    session = DataSession(raw=df)

    with pytest.raises(ValueError, match="not numeric"):
        create_figure(session, "Histogram", "text_col")

    with pytest.raises(ValueError, match="constant"):
        create_figure(session, "Histogram", "const_num")

    with pytest.raises(ValueError, match="constant"):
        create_figure(session, "Scatter Plot", "const_num", "valid_num")

    with pytest.raises(ValueError, match="both X and Y"):
        create_figure(session, "Scatter Plot", "valid_num", None)

    with pytest.raises(ValueError, match="numeric and non-constant"):
        create_figure(session, "Box Plot", "const_num")

    with pytest.raises(ValueError, match="must be numeric"):
        create_figure(session, "Bar Plot", "text_col", "text_col")


# ---------------------------------------------------------------------------
# 7. Export (CSV Reload, PNG/PDF/SVG Charts, Audit Log .md/.txt)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("sep", [",", ";"])
def test_export_csv_and_reload(tmp_path, sep):
    df = pd.DataFrame({"id": [1, 2], "city": ["Opole", "Gdansk"], "val": [12.5, 34.0]})
    session = DataSession(raw=df, filename="orig.csv")

    out_path = tmp_path / f"cleaned_{'comma' if sep == ',' else 'semi'}.csv"
    session.export_csv(out_path, sep=sep)

    reloaded = DataSession.from_csv(out_path)
    assert reloaded.current.shape == (2, 3)
    assert reloaded.current.equals(session.current)

    with pytest.raises(ValueError, match="Unsupported CSV separator"):
        session.export_csv(tmp_path / "bad.csv", sep="|")


def test_export_figure_png_pdf_svg(tmp_path):
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, 5.0]})
    session = DataSession(raw=df)
    fig = create_figure(session, "Histogram", "x")

    png_path = tmp_path / "plot.png"
    pdf_path = tmp_path / "plot.pdf"
    svg_path = tmp_path / "plot.svg"

    export_figure(fig, png_path, session)
    export_figure(fig, pdf_path, session)
    export_figure(fig, svg_path, session)

    assert png_path.read_bytes().startswith(b"\x89PNG")
    assert pdf_path.read_bytes().startswith(b"%PDF")
    assert "<svg" in svg_path.read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="No chart generated"):
        export_figure(None, png_path)

    with pytest.raises(ValueError, match="Unsupported file extension"):
        export_figure(fig, tmp_path / "plot.bmp")


def test_export_audit_log_md_and_txt(tmp_path):
    df = pd.DataFrame({"a": [1, 1, 2]})
    session = DataSession(raw=df, filename="test.csv")
    session.drop_duplicate_rows()

    md_path = tmp_path / "report.md"
    txt_path = tmp_path / "report.txt"

    session.export_audit_log(md_path)
    session.export_audit_log(txt_path)

    md_text = md_path.read_text(encoding="utf-8")
    txt_text = txt_path.read_text(encoding="utf-8")

    assert "# Data Quality & Cleaning Audit Report" in md_text
    assert "| Rows | 3 | 2 |" in md_text
    assert "Dropped fully duplicated rows: 1 removed" in md_text

    assert "DATA QUALITY & CLEANING AUDIT REPORT" in txt_text
    assert "Rows                 : 3 -> 2" in txt_text

    with pytest.raises(ValueError, match="Unsupported report format"):
        session.export_audit_log(tmp_path / "report.json")