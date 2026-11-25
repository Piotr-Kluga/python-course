import pandas as pd
import pytest
from matplotlib.figure import Figure

import logic


@pytest.fixture(autouse=True)
def reset_logic_state():
    """Resets global state in logic.py before and after each test."""
    logic.raw_df = None
    logic.current_df = None
    logic.audit_log = []
    logic.current_filename = ""
    yield
    logic.raw_df = None
    logic.current_df = None
    logic.audit_log = []
    logic.current_filename = ""


def set_test_data(df, filename=""):
    logic.raw_df = df.copy(deep=True)
    logic.current_df = df.copy(deep=True)
    logic.current_filename = filename
    logic.audit_log = []


def test_from_csv_comma_and_semicolon(tmp_path):
    comma_file = tmp_path / "comma.csv"
    comma_file.write_text("id,name,score\n1,Alice,10.5\n2,Bob,20.0\n", encoding="utf-8")

    semi_file = tmp_path / "semicolon.csv"
    semi_file.write_text("id;name;score\n1;Alice;10.5\n2;Bob;20.0\n", encoding="utf-8")

    logic.load_csv_file(comma_file)
    assert logic.current_df.shape == (2, 3)
    assert list(logic.current_df.columns) == ["id", "name", "score"]
    assert logic.current_filename == "comma.csv"
    assert any("Loaded 'comma.csv'" in log for log in logic.audit_log)

    logic.load_csv_file(semi_file)
    assert logic.current_df.shape == (2, 3)
    assert list(logic.current_df.columns) == ["id", "name", "score"]
    assert logic.current_filename == "semicolon.csv"


def test_from_csv_latin1_and_empty_error(tmp_path):
    latin1_file = tmp_path / "latin1.csv"
    latin1_file.write_bytes("id,city\n1,café\n".encode("latin1"))

    logic.load_csv_file(latin1_file)
    assert logic.current_df.loc[0, "city"] == "café"

    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("id,city\n", encoding="utf-8")

    with pytest.raises(ValueError, match="no records"):
        logic.load_csv_file(empty_file)


def test_profile_summary_and_descriptive_stats():
    df = pd.DataFrame(
        {
            "age": [20.0, 30.0, None, 20.0],
            "city": ["Opole", "Warsaw", None, "Opole"],
        }
    )
    set_test_data(df, filename="sample.csv")

    summary = logic.get_summary()
    assert summary == {"rows": 4, "cols": 2, "missing": 2, "duplicates": 1}

    profile = logic.get_column_profile().set_index("Column")
    assert profile.loc["age", "Non-Null"] == 3
    assert profile.loc["age", "Missing"] == 1
    assert profile.loc["age", "Missing %"] == "25.0%"
    assert profile.loc["age", "Unique"] == 2

    stats = logic.get_descriptive_stats()
    assert "Statistic" in stats.columns
    assert "mean" in stats["Statistic"].values


def test_reset_restores_raw_data():
    df = pd.DataFrame({"x": [1.0, None, 3.0], "y": ["a", "b", "c"]})
    set_test_data(df)

    logic.handle_missing_data("drop_any_missing_rows")
    assert len(logic.current_df) == 2
    assert len(logic.raw_df) == 3

    logic.reset_data()
    assert logic.current_df.equals(logic.raw_df)
    assert logic.audit_log[-1] == "Reset dataset to raw state."


def test_missing_data_diagnostics_and_cleanup():
    df = pd.DataFrame(
        {
            "num": [10.0, None, 20.0, None],
            "txt": ["ok", None, "good", None],
            "empty_col": [None, None, None, None],
        }
    )
    set_test_data(df)

    diag = logic.get_missing_diagnostics()
    assert diag["fully_empty_cols"] == ["empty_col"]
    assert diag["fully_empty_rows"] == 2
    assert diag["partial_empty_rows"] == 2
    assert "num" in diag["partial_empty_cols"]

    # Drop fully empty column -> rows 0 and 2 now have 0 missing cells
    msg_cols = logic.handle_missing_data("drop_empty_cols")
    assert "empty_col" not in logic.current_df.columns
    assert "1 removed" in msg_cols

    diag_after_col_drop = logic.get_missing_diagnostics()
    assert diag_after_col_drop["fully_empty_cols"] == []
    assert diag_after_col_drop["fully_empty_rows"] == 2
    assert diag_after_col_drop["partial_empty_rows"] == 0

    # Drop fully empty rows
    msg_rows = logic.handle_missing_data("drop_empty_rows")
    assert len(logic.current_df) == 2
    assert "2 removed" in msg_rows

    # Re-test partial missing filling (mean, const, min, max)
    df_partial = pd.DataFrame(
        {
            "num": [10.0, None, 30.0],
            "txt": ["a", "b", None],
        }
    )
    set_test_data(df_partial)
    assert logic.get_missing_diagnostics()["partial_empty_rows"] == 2
    assert logic.get_missing_diagnostics()["fully_empty_rows"] == 0

    msg_mean = logic.handle_missing_data("fill_mean")
    assert "Filled 2 missing cells" in msg_mean
    assert logic.current_df.loc[1, "num"] == 20.0
    assert logic.current_df.loc[2, "txt"] == "unknown"
    assert logic.get_before_after_summary()["raw_missing"] == 2
    assert logic.get_before_after_summary()["cur_missing"] == 0

    logic.reset_data()
    logic.handle_missing_data("fill_const")
    assert logic.current_df.loc[1, "num"] == 0.0
    assert logic.current_df.loc[2, "txt"] == "unknown"

    logic.reset_data()
    logic.handle_missing_data("fill_min")
    assert logic.current_df.loc[1, "num"] == 10.0

    logic.reset_data()
    logic.handle_missing_data("fill_max")
    assert logic.current_df.loc[1, "num"] == 30.0

    # No missing values remaining
    assert logic.handle_missing_data("fill_mean") == "No missing values to clean."

    # Invalid strategy
    logic.reset_data()
    with pytest.raises(ValueError, match="Unknown missing-data strategy"):
        logic.handle_missing_data("invalid_strategy")


def test_duplicates_detection_pairing_and_removal():
    df = pd.DataFrame(
        {
            "id": [1, 2, 1, 1],
            "name": ["Anna", "Jan", "Anna", "Anna"],
            "score": [10, 20, 99, 10],
            "score_copy": [10, 20, 99, 10],
        }
    )
    set_test_data(df)

    diag = logic.get_duplicate_diagnostics()
    assert diag["extra_dup_rows"] == 1
    assert diag["total_involved_rows"] == 2
    assert diag["dup_cols"] == ["score_copy"]

    # Identical duplicate rows must be paired adjacent to one another
    preview = diag["dup_rows_preview"]
    assert list(preview.iloc[0]) == list(preview.iloc[1])

    removed_rows = logic.drop_duplicate_rows()
    assert removed_rows == 1
    assert len(logic.current_df) == 3
    assert 99 in logic.current_df["score"].values
    assert len(logic.raw_df) == 4

    dropped_cols = logic.drop_duplicate_columns()
    assert dropped_cols == ["score_copy"]
    assert "score_copy" not in logic.current_df.columns


def test_outlier_and_range_detection_does_not_mutate_data():
    regions = ["central"] * 10 + ["north"] * 10 + ["east"]
    scores = [10.0] * 10 + [12.0] * 10 + [1000.0]
    df = pd.DataFrame({"region": regions, "score": scores})
    set_test_data(df)

    assert int(logic.iqr_mask("score").sum()) == 1
    assert int(logic.text_outlier_mask("region").sum()) == 1

    num_diag = logic.get_outlier_diagnostics("score")
    txt_diag = logic.get_outlier_diagnostics("region")
    assert num_diag["count"] == 1
    assert txt_diag["count"] == 1
    assert txt_diag["outliers_preview"]["region"].iloc[0] == "east"

    ranges = logic.get_all_ranges().set_index("Column")
    assert ranges.loc["region", "Min"] == "central"
    assert ranges.loc["region", "Max"] == "north"
    assert ranges.loc["score", "Outliers"] == 1

    # Verify zero unintended mutations
    assert logic.current_df.equals(logic.raw_df)


def test_apply_range_rules():
    df = pd.DataFrame(
        {
            "val": [0.0, 5.0, 10.0, 50.0],
            "region": ["central", "east", "north", "south"],
        }
    )
    set_test_data(df)

    # Numeric clip
    assert logic.apply_range_rule("val", "2", "10", "clip") == 2
    assert logic.current_df["val"].min() == 2.0
    assert logic.current_df["val"].max() == 10.0

    # Numeric drop
    logic.reset_data()
    assert logic.apply_range_rule("val", "0", "10", "drop") == 1
    assert len(logic.current_df) == 3

    # Numeric rescale
    logic.reset_data()
    assert logic.apply_range_rule("val", "0", "1", "rescale") == 4
    assert logic.current_df["val"].min() == pytest.approx(0.0)
    assert logic.current_df["val"].max() == pytest.approx(1.0)

    # Text alphabetical clip and drop
    logic.reset_data()
    assert logic.apply_range_rule("region", "central", "north", "clip") == 1
    assert logic.current_df.loc[3, "region"] == "north"

    logic.reset_data()
    assert logic.apply_range_rule("region", "central", "north", "drop") == 1
    assert "south" not in logic.current_df["region"].values

    # Validation errors
    with pytest.raises(ValueError, match="strictly less"):
        logic.apply_range_rule("val", "10", "5", "clip")
    with pytest.raises(ValueError, match="only supported for numeric"):
        logic.apply_range_rule("region", "a", "z", "rescale")


def test_handle_outliers():
    regions = ["central"] * 12 + ["north"] * 8 + ["east"]
    scores = [10.0] * 10 + [20.0] * 10 + [500.0]
    df = pd.DataFrame({"region": regions, "score": scores})
    set_test_data(df)

    # Numeric: to_max
    assert logic.handle_outliers("score", "to_max") == 1
    assert logic.current_df["score"].max() == 20.0

    # Numeric: over_max (+5% of span 10 -> 20.5)
    logic.reset_data()
    assert logic.handle_outliers("score", "over_max") == 1
    assert logic.current_df.loc[20, "score"] == pytest.approx(20.5)

    # Numeric: to_mean (mean of inliers is 15.0)
    logic.reset_data()
    assert logic.handle_outliers("score", "to_mean") == 1
    assert logic.current_df.loc[20, "score"] == pytest.approx(15.0)

    # Numeric: manual
    logic.reset_data()
    assert logic.handle_outliers("score", "manual", custom_value="25") == 1
    assert logic.current_df.loc[20, "score"] == 25.0

    # Numeric: delete
    logic.reset_data()
    assert logic.handle_outliers("score", "delete") == 1
    assert len(logic.current_df) == 20

    # Text: to_mode and manual
    logic.reset_data()
    assert logic.handle_outliers("region", "to_mode") == 1
    assert logic.current_df.loc[20, "region"] == "central"

    logic.reset_data()
    assert logic.handle_outliers("region", "manual", custom_value="west") == 1
    assert logic.current_df.loc[20, "region"] == "west"

    # Empty manual value blocked
    logic.reset_data()
    with pytest.raises(ValueError, match="manual replacement value"):
        logic.handle_outliers("region", "manual", custom_value="   ")


def test_visualizations_valid_charts_and_titles():
    df = pd.DataFrame(
        {
            "x": [1.0, 2.0, 3.0, 4.0],
            "y": [2.0, 4.0, 6.0, 8.0],
            "cat": ["A", "A", "B", "B"],
        }
    )
    set_test_data(df)

    assert logic.suggest_plot_title("Histogram", "x") == "Distribution of x"
    assert logic.suggest_plot_title("Scatter Plot", "x", "y") == "x vs y"

    hist_fig = logic.create_figure("Histogram", "x")
    scatter_fig = logic.create_figure("Scatter Plot", "x", "y", title="Custom Scatter")
    box_fig = logic.create_figure("Box Plot", "cat", "y")
    bar_fig = logic.create_figure("Bar Plot", "cat")

    assert all(isinstance(f, Figure) for f in [hist_fig, scatter_fig, box_fig, bar_fig])
    assert "Pearson r = 1.000" in scatter_fig.axes[0].get_title()
    assert "Custom Scatter" in scatter_fig.axes[0].get_title()


def test_visualizations_blocked_for_constant_or_non_numeric():
    df = pd.DataFrame(
        {
            "const_num": [5.0, 5.0, 5.0, 5.0],
            "text_col": ["a", "b", "c", "d"],
            "valid_num": [1.0, 2.0, 3.0, 4.0],
        }
    )
    set_test_data(df)

    with pytest.raises(ValueError, match="not numeric"):
        logic.create_figure("Histogram", "text_col")

    with pytest.raises(ValueError, match="constant"):
        logic.create_figure("Histogram", "const_num")

    with pytest.raises(ValueError, match="constant"):
        logic.create_figure("Scatter Plot", "const_num", "valid_num")

    with pytest.raises(ValueError, match="both X and Y"):
        logic.create_figure("Scatter Plot", "valid_num", None)

    with pytest.raises(ValueError, match="numeric and non-constant"):
        logic.create_figure("Box Plot", "const_num")

    with pytest.raises(ValueError, match="must be numeric"):
        logic.create_figure("Bar Plot", "text_col", "text_col")


@pytest.mark.parametrize("sep", [",", ";"])
def test_export_csv_and_reload(tmp_path, sep):
    df = pd.DataFrame(
        {"id": [1, 2], "city": ["Opole", "Gdansk"], "val": [12.5, 34.0]}
    )
    set_test_data(df, filename="orig.csv")
    expected_df = logic.current_df.copy(deep=True)

    out_path = tmp_path / f"cleaned_{'comma' if sep == ',' else 'semi'}.csv"
    logic.export_csv(out_path, sep=sep)

    logic.load_csv_file(out_path)
    assert logic.current_df.shape == (2, 3)
    assert logic.current_df.equals(expected_df)

    with pytest.raises(ValueError, match="Unsupported CSV separator"):
        logic.export_csv(tmp_path / "bad.csv", sep="|")


def test_export_figure_png_pdf_svg(tmp_path):
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, 5.0]})
    set_test_data(df)
    fig = logic.create_figure("Histogram", "x")

    png_path = tmp_path / "plot.png"
    pdf_path = tmp_path / "plot.pdf"
    svg_path = tmp_path / "plot.svg"

    logic.export_figure(fig, png_path)
    logic.export_figure(fig, pdf_path)
    logic.export_figure(fig, svg_path)

    assert png_path.read_bytes().startswith(b"\x89PNG")
    assert pdf_path.read_bytes().startswith(b"%PDF")
    assert "<svg" in svg_path.read_text(encoding="utf-8")
    assert any("plot.png" in entry for entry in logic.audit_log)

    with pytest.raises(ValueError, match="No chart generated"):
        logic.export_figure(None, png_path)

    with pytest.raises(ValueError, match="Unsupported file extension"):
        logic.export_figure(fig, tmp_path / "plot.bmp")


def test_export_audit_log_md_and_txt(tmp_path):
    df = pd.DataFrame({"a": [1, 1, 2]})
    set_test_data(df, filename="test.csv")
    logic.drop_duplicate_rows()

    md_path = tmp_path / "report.md"
    txt_path = tmp_path / "report.txt"

    logic.export_audit_log(md_path)
    logic.export_audit_log(txt_path)

    md_text = md_path.read_text(encoding="utf-8")
    txt_text = txt_path.read_text(encoding="utf-8")

    assert "# Data Quality & Cleaning Audit Report" in md_text
    assert "| Rows | 3 | 2 |" in md_text
    assert "Dropped fully duplicated rows: 1 removed" in md_text

    assert "DATA QUALITY & CLEANING AUDIT REPORT" in txt_text
    assert "Rows                 : 3 -> 2" in txt_text

    with pytest.raises(ValueError, match="Unsupported report format"):
        logic.export_audit_log(tmp_path / "report.json")