import os
from datetime import datetime
import pandas as pd
from matplotlib.figure import Figure
import seaborn as sns

ALLOWED_CSV_SEPARATORS = (",", ";")
ALLOWED_REPORT_EXTS = (".txt", ".md")
ALLOWED_IMAGE_EXTS = (".png", ".pdf", ".svg", ".jpg", ".jpeg")
PREVIEW_ROW_LIMIT = 50

raw_df = None
current_df = None
audit_log = []
current_filename = ""


def is_data_loaded() -> bool:
    return current_df is not None


def load_csv_file(file_path):
    """Loads a CSV file into global state and resets the audit log."""
    global raw_df, current_df, audit_log, current_filename

    try:
        frame = pd.read_csv(file_path, sep=None, engine="python")
    except UnicodeDecodeError:
        frame = pd.read_csv(file_path, sep=None, engine="python", encoding="latin1")

    if frame.empty:
        raise ValueError("The selected CSV file contains no records.")

    raw_df = frame
    current_df = frame.copy(deep=True)
    current_filename = os.path.basename(file_path)
    audit_log = [
        f"Loaded '{current_filename}' ({len(frame)} rows, {len(frame.columns)} cols)"
    ]


def reset_data():
    """Restores the working dataset back to the original loaded CSV."""
    global current_df

    current_df = raw_df.copy(deep=True)
    audit_log.append("Reset dataset to raw state.")


def get_summary():
    return {
        "rows": len(current_df),
        "cols": len(current_df.columns),
        "missing": int(current_df.isna().sum().sum()),
        "duplicates": int(current_df.duplicated().sum()),
    }


def get_missing_diagnostics():
    """Returns fully empty vs partially empty rows and columns for UI preview."""
    df = current_df
    col_missing = df.isna().sum()
    row_missing = df.isna().sum(axis=1)

    fully_empty_cols = col_missing[col_missing == len(df)].index.tolist()
    partial_empty_cols = {}
    for col, cnt in col_missing.items():
        if 0 < cnt < len(df):
            partial_empty_cols[col] = (int(cnt), round(cnt / len(df) * 100, 1))

    fully_empty_rows = int((row_missing == len(df.columns)).sum())
    partial_empty_rows = int(
        ((row_missing > 0) & (row_missing < len(df.columns))).sum()
    )

    return {
        "fully_empty_cols": fully_empty_cols,
        "partial_empty_cols": partial_empty_cols,
        "fully_empty_rows": fully_empty_rows,
        "partial_empty_rows": partial_empty_rows,
        "affected_rows_preview": df[row_missing > 0].head(PREVIEW_ROW_LIMIT),
    }


def get_duplicate_diagnostics():
    df = current_df
    dup_row_mask = df.duplicated(keep=False)
    extra_dup_rows = int(df.duplicated(keep="first").sum())

    # Sort duplicated rows by all columns so identical rows sit right under each other
    dup_rows = df[dup_row_mask].sort_values(
        by=list(df.columns),
        key=lambda s: s.astype(str),
    )

    dup_col_mask = df.T.duplicated(keep="first")
    dup_cols = df.columns[dup_col_mask].tolist()

    return {
        "extra_dup_rows": extra_dup_rows,
        "total_involved_rows": int(dup_row_mask.sum()),
        "dup_rows_preview": dup_rows.head(PREVIEW_ROW_LIMIT),
        "dup_cols": dup_cols,
    }


def handle_missing_data(strategy):
    global current_df

    df = current_df
    before_rows, before_cols = df.shape
    before_missing = int(df.isna().sum().sum())

    if before_missing == 0:
        return "No missing values to clean."

    num_cols = df.select_dtypes(include="number").columns.tolist()
    obj_cols = df.select_dtypes(exclude="number").columns.tolist()

    if strategy == "drop_empty_rows":
        current_df = df.dropna(how="all").copy()
        removed = before_rows - len(current_df)
        msg = f"Dropped fully empty rows: {removed} removed (rows: {before_rows} -> {len(current_df)})"

    elif strategy == "drop_any_missing_rows":
        current_df = df.dropna(how="any").copy()
        removed = before_rows - len(current_df)
        msg = f"Dropped rows with any missing value: {removed} removed (rows: {before_rows} -> {len(current_df)})"

    elif strategy == "drop_empty_cols":
        current_df = df.dropna(axis=1, how="all").copy()
        removed = before_cols - len(current_df.columns)
        msg = f"Dropped fully empty columns: {removed} removed (cols: {before_cols} -> {len(current_df.columns)})"

    elif strategy == "fill_mean":
        updated = df.copy()
        for col in num_cols:
            if updated[col].isna().any():
                updated[col] = updated[col].fillna(updated[col].mean())
        updated[obj_cols] = updated[obj_cols].fillna("unknown")
        current_df = updated
        filled = before_missing - int(current_df.isna().sum().sum())
        msg = f"Filled {filled} missing cells (numeric: Mean, text: 'unknown')"

    elif strategy == "fill_const":
        updated = df.copy()
        updated[num_cols] = updated[num_cols].fillna(0)
        updated[obj_cols] = updated[obj_cols].fillna("unknown")
        current_df = updated
        filled = before_missing - int(current_df.isna().sum().sum())
        msg = f"Filled {filled} missing cells (numeric: 0, text: 'unknown')"

    elif strategy == "fill_min":
        updated = df.copy()
        for col in num_cols:
            if updated[col].isna().any():
                updated[col] = updated[col].fillna(updated[col].min())
        updated[obj_cols] = updated[obj_cols].fillna("unknown")
        current_df = updated
        filled = before_missing - int(current_df.isna().sum().sum())
        msg = f"Filled {filled} missing cells (numeric: Min, text: 'unknown')"

    elif strategy == "fill_max":
        updated = df.copy()
        for col in num_cols:
            if updated[col].isna().any():
                updated[col] = updated[col].fillna(updated[col].max())
        updated[obj_cols] = updated[obj_cols].fillna("unknown")
        current_df = updated
        filled = before_missing - int(current_df.isna().sum().sum())
        msg = f"Filled {filled} missing cells (numeric: Max, text: 'unknown')"

    else:
        raise ValueError(f"Unknown missing-data strategy: {strategy}")

    audit_log.append(msg)
    return msg


def drop_duplicate_rows():
    global current_df

    before = len(current_df)
    current_df = current_df.drop_duplicates().copy()
    removed = before - len(current_df)
    audit_log.append(
        f"Dropped fully duplicated rows: {removed} removed (rows: {before} -> {len(current_df)})"
    )
    return removed


def drop_duplicate_columns():
    global current_df

    dup_col_mask = current_df.T.duplicated(keep="first")
    dropped = current_df.columns[dup_col_mask].tolist()
    if dropped:
        current_df = current_df.loc[:, ~dup_col_mask].copy()
        audit_log.append(
            f"Dropped fully duplicated columns ({len(dropped)}): {', '.join(dropped)}"
        )
    return dropped


def is_numeric_column(column) -> bool:
    return pd.api.types.is_numeric_dtype(current_df[column])


def iqr_mask(column, factor=1.5):
    values = pd.to_numeric(current_df[column], errors="coerce")
    q1, q3 = values.quantile([0.25, 0.75])
    iqr = q3 - q1
    if pd.isna(iqr) or iqr == 0:
        return pd.Series(False, index=current_df.index)
    return (values < q1 - factor * iqr) | (values > q3 + factor * iqr)


def text_outlier_mask(column, min_freq_pct=0.05):
    """Uses one-hot encoding to flag rare categories below min_freq_pct of non-null rows."""
    s = current_df[column]
    non_null_count = int(s.notna().sum())
    if non_null_count == 0:
        return pd.Series(False, index=current_df.index)

    one_hot = pd.get_dummies(s, dummy_na=False)
    counts = one_hot.sum(axis=0)

    # Avoid flagging every row in unique-ID columns where all counts are 1
    if counts.empty or counts.max() <= 1:
        return pd.Series(False, index=current_df.index)

    rare_categories = counts[(counts / non_null_count) < min_freq_pct].index
    return s.isin(rare_categories)


def get_all_ranges():
    rows = []
    for col in current_df.columns:
        if is_numeric_column(col):
            s = pd.to_numeric(current_df[col], errors="coerce").dropna()
            out_cnt = int(iqr_mask(col).sum())
            rows.append(
                {
                    "Column": col,
                    "Type": "Numeric",
                    "Min": round(float(s.min()), 4) if not s.empty else None,
                    "Max": round(float(s.max()), 4) if not s.empty else None,
                    "Mean / Mode": round(float(s.mean()), 4) if not s.empty else None,
                    "Outliers": out_cnt,
                }
            )
        else:
            s = current_df[col].dropna().astype(str)
            out_cnt = int(text_outlier_mask(col).sum())
            mode_val = s.mode().iloc[0] if not s.empty else None
            rows.append(
                {
                    "Column": col,
                    "Type": "Text",
                    "Min": str(s.min()) if not s.empty else None,
                    "Max": str(s.max()) if not s.empty else None,
                    "Mean / Mode": mode_val,
                    "Outliers": out_cnt,
                }
            )
    return pd.DataFrame(rows)


def apply_range_rule(column, new_min, new_max, mode):
    global current_df

    if is_numeric_column(column):
        lo = float(new_min)
        hi = float(new_max)
        if lo >= hi:
            raise ValueError("New Min must be strictly less than New Max.")

        s = pd.to_numeric(current_df[column], errors="coerce")

        if mode == "clip":
            affected = int(((s < lo) | (s > hi)).sum())
            current_df[column] = s.clip(lower=lo, upper=hi)
            audit_log.append(
                f"Range clip on '{column}' to [{lo}, {hi}]: {affected} values clamped"
            )
            return affected

        elif mode == "drop":
            mask = (s >= lo) & (s <= hi)
            before = len(current_df)
            current_df = current_df[mask | s.isna()].copy()
            removed = before - len(current_df)
            audit_log.append(
                f"Range drop on '{column}' outside [{lo}, {hi}]: {removed} rows removed"
            )
            return removed

        elif mode == "rescale":
            cur_min = float(s.min())
            cur_max = float(s.max())
            if cur_min == cur_max:
                raise ValueError(
                    f"Column '{column}' is constant ({cur_min}) and cannot be rescaled."
                )
            current_df[column] = lo + (s - cur_min) * (hi - lo) / (cur_max - cur_min)
            affected = int(s.notna().sum())
            audit_log.append(f"Rescaled '{column}' to [{lo}, {hi}] ({affected} values)")
            return affected

    else:
        # Alphabetical range for text columns
        lo = str(new_min).strip()
        hi = str(new_max).strip()
        if lo > hi:
            raise ValueError(
                "Alphabetical Min must come before or equal Alphabetical Max."
            )

        s = current_df[column].astype(str)
        valid_mask = current_df[column].notna()

        if mode == "clip":
            below = valid_mask & (s < lo)
            above = valid_mask & (s > hi)
            affected = int((below | above).sum())
            current_df.loc[below, column] = lo
            current_df.loc[above, column] = hi
            audit_log.append(
                f"Alphabetical clip on '{column}' to ['{lo}', '{hi}']: {affected} values clamped"
            )
            return affected

        elif mode == "drop":
            keep = (~valid_mask) | ((s >= lo) & (s <= hi))
            before = len(current_df)
            current_df = current_df[keep].copy()
            removed = before - len(current_df)
            audit_log.append(
                f"Alphabetical drop on '{column}' outside ['{lo}', '{hi}']: {removed} rows removed"
            )
            return removed

        elif mode == "rescale":
            raise ValueError("Rescaling is only supported for numeric columns.")

    raise ValueError(f"Unknown range mode: {mode}")


def get_outlier_diagnostics(column, factor=1.5):
    is_num = is_numeric_column(column)
    if is_num:
        mask = iqr_mask(column, factor)
        method = f"IQR ({factor}x)"
    else:
        mask = text_outlier_mask(column)
        method = "One-Hot Rare Category (<5%)"

    return {
        "count": int(mask.sum()),
        "method": method,
        "is_numeric": is_num,
        "outliers_preview": current_df[mask].head(PREVIEW_ROW_LIMIT),
    }


def handle_outliers(column, action, custom_value=None, factor=1.5):
    global current_df

    is_num = is_numeric_column(column)
    mask = iqr_mask(column, factor) if is_num else text_outlier_mask(column)
    count = int(mask.sum())
    if count == 0:
        return 0

    if action == "delete":
        current_df = current_df[~mask].copy()
        audit_log.append(f"Outliers on '{column}': deleted {count} rows")
        return count

    if action == "manual":
        if custom_value is None or str(custom_value).strip() == "":
            raise ValueError("Please enter a manual replacement value.")
        target = float(custom_value) if is_num else str(custom_value)
        current_df.loc[mask, column] = target
        audit_log.append(
            f"Outliers on '{column}': manually set {count} values to '{target}'"
        )
        return count

    if is_num:
        values = pd.to_numeric(current_df[column], errors="coerce")
        inliers = values[~mask].dropna()
        if action == "to_max":
            target = float(inliers.max())
        elif action == "over_max":
            span = float(inliers.max() - inliers.min())
            offset = 0.05 * span if span > 0 else abs(inliers.max()) * 0.05
            target = float(inliers.max() + offset)
        elif action == "to_mean":
            target = float(inliers.mean())
        else:
            raise ValueError(f"Unsupported numeric outlier action: {action}")

        current_df.loc[mask, column] = target
        audit_log.append(
            f"Outliers on '{column}': set {count} values ({action}) to {target:.4f}"
        )
    else:
        inliers = current_df.loc[~mask, column].dropna()
        if action == "to_mode" and not inliers.empty:
            target = inliers.mode().iloc[0]
            current_df.loc[mask, column] = target
            audit_log.append(
                f"Outliers on '{column}': set {count} rare values to mode '{target}'"
            )
        else:
            raise ValueError(f"Unsupported text outlier action: {action}")

    return count


def export_csv(file_path, sep=","):
    if sep not in ALLOWED_CSV_SEPARATORS:
        raise ValueError("Unsupported CSV separator. Please choose ',' or ';'.")

    current_df.to_csv(file_path, sep=sep, index=False, encoding="utf-8")
    file_name = os.path.basename(file_path)
    audit_log.append(
        f"Exported cleaned CSV to '{file_name}' (separator: '{sep}', rows: {len(current_df)})"
    )


def get_before_after_summary():
    return {
        "raw_rows": len(raw_df),
        "cur_rows": len(current_df),
        "raw_cols": len(raw_df.columns),
        "cur_cols": len(current_df.columns),
        "raw_missing": int(raw_df.isna().sum().sum()),
        "cur_missing": int(current_df.isna().sum().sum()),
        "raw_duplicates": int(raw_df.duplicated().sum()),
        "cur_duplicates": int(current_df.duplicated().sum()),
    }


def get_column_profile():
    df = current_df
    total_rows = len(df)
    rows = []

    for col in df.columns:
        s = df[col]
        missing_cnt = int(s.isna().sum())
        missing_pct = round((missing_cnt / total_rows) * 100, 2) if total_rows > 0 else 0.0
        sample_values = []
        for v in s.dropna().unique()[:3]:
            sample_values.append(str(v))
        samples = ", ".join(sample_values) or "-"

        rows.append(
            {
                "Column": col,
                "Type": str(s.dtype),
                "Non-Null": int(s.notna().sum()),
                "Missing": missing_cnt,
                "Missing %": f"{missing_pct}%",
                "Unique": int(s.nunique(dropna=True)),
                "Sample Values": samples,
            }
        )

    return pd.DataFrame(rows)


def get_descriptive_stats():
    stats = current_df.describe(include="all").round(4)
    stats.insert(0, "Statistic", stats.index)
    return stats.reset_index(drop=True)


def export_audit_log(file_path):
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()
    if ext not in ALLOWED_REPORT_EXTS:
        raise ValueError("Unsupported report format. Please choose .txt or .md.")

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary = get_before_after_summary()

    if ext == ".md":
        lines = [
            "# Data Quality & Cleaning Audit Report",
            "",
            f"- **Source File:** `{current_filename}`",
            f"- **Generated:** {timestamp}",
            "",
            "## Dataset Comparison (Raw vs. Current)",
            "",
            "| Metric | Raw | Current |",
            "| :--- | :---: | :---: |",
            f"| Rows | {summary['raw_rows']} | {summary['cur_rows']} |",
            f"| Columns | {summary['raw_cols']} | {summary['cur_cols']} |",
            f"| Missing Cells | {summary['raw_missing']} | {summary['cur_missing']} |",
            f"| Exact Duplicate Rows | {summary['raw_duplicates']} | {summary['cur_duplicates']} |",
            "",
            "## Operation Log",
            "",
        ]
    else:
        lines = [
            "DATA QUALITY & CLEANING AUDIT REPORT",
            "=" * 42,
            f"Source File : {current_filename}",
            f"Generated   : {timestamp}",
            "",
            "DATASET COMPARISON (RAW -> CURRENT)",
            "-" * 42,
            f"Rows                 : {summary['raw_rows']} -> {summary['cur_rows']}",
            f"Columns              : {summary['raw_cols']} -> {summary['cur_cols']}",
            f"Missing Cells        : {summary['raw_missing']} -> {summary['cur_missing']}",
            f"Exact Duplicate Rows : {summary['raw_duplicates']} -> {summary['cur_duplicates']}",
            "",
            "OPERATION LOG",
            "-" * 42,
        ]

    for idx, entry in enumerate(audit_log, start=1):
        lines.append(f"{idx}. {entry}")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def suggest_plot_title(chart_type, x_col, y_col=None):
    if chart_type == "Histogram":
        return f"Distribution of {x_col}"
    if chart_type == "Scatter Plot":
        return f"{x_col} vs {y_col}"
    if chart_type == "Box Plot":
        if y_col and y_col != "None":
            return f"Distribution of {y_col} by {x_col}"
        return f"Box Plot of {x_col}"
    if chart_type == "Bar Plot":
        if y_col and y_col != "None":
            return f"Average {y_col} by {x_col}"
        return f"Count of {x_col}"
    return f"{chart_type}: {x_col}"


def create_figure(chart_type, x_col, y_col=None, title=None):
    df = current_df
    if x_col not in df.columns:
        raise ValueError("Please select a valid X column.")

    if not y_col or y_col == "None":
        y_col = None

    if title and title.strip():
        plot_title = title.strip()
    else:
        plot_title = suggest_plot_title(chart_type, x_col, y_col)

    fig = Figure(figsize=(7.5, 4.5), dpi=100)
    ax = fig.add_subplot(111)

    if chart_type == "Histogram":
        data = pd.to_numeric(df[x_col], errors="coerce").dropna()
        if data.empty:
            raise ValueError(
                f"Column '{x_col}' is not numeric and cannot be plotted as a histogram."
            )
        if data.nunique() <= 1:
            raise ValueError(
                f"Column '{x_col}' has a constant value ({data.iloc[0]}). Histogram blocked."
            )
        sns.histplot(data, bins="auto", kde=True, ax=ax, color="#2980b9")
        ax.set(title=plot_title, xlabel=x_col, ylabel="Count")

    elif chart_type == "Scatter Plot":
        if not y_col or y_col not in df.columns:
            raise ValueError("Scatter Plot requires both X and Y numeric columns.")
        x_num = pd.to_numeric(df[x_col], errors="coerce")
        y_num = pd.to_numeric(df[y_col], errors="coerce")
        valid = pd.DataFrame({x_col: x_num, y_col: y_num}).dropna()
        if valid.empty:
            raise ValueError(
                "Selected columns do not contain enough numeric pairs for a scatter plot."
            )
        if valid[x_col].nunique() <= 1 or valid[y_col].nunique() <= 1:
            raise ValueError("Cannot plot scatter/correlation for a constant column.")

        corr = valid[x_col].corr(valid[y_col])
        sns.scatterplot(data=valid, x=x_col, y=y_col, ax=ax, color="#27ae60", alpha=0.75)
        ax.set(
            title=f"{plot_title}  (Pearson r = {corr:.3f})",
            xlabel=x_col,
            ylabel=y_col,
        )

    elif chart_type == "Box Plot":
        if y_col:
            y_num = pd.to_numeric(df[y_col], errors="coerce")
            valid = pd.DataFrame({x_col: df[x_col].astype(str), y_col: y_num}).dropna()
            if valid.empty or valid[y_col].nunique() <= 1:
                raise ValueError(
                    f"Y column '{y_col}' must be numeric and non-constant for a box plot."
                )
            sns.boxplot(data=valid, x=x_col, y=y_col, ax=ax)
            ax.set(title=plot_title, xlabel=x_col, ylabel=y_col)
            ax.tick_params(axis="x", rotation=30)
        else:
            x_num = pd.to_numeric(df[x_col], errors="coerce").dropna()
            if x_num.empty or x_num.nunique() <= 1:
                raise ValueError(
                    f"Column '{x_col}' must be numeric and non-constant for a box plot."
                )
            sns.boxplot(x=x_num, ax=ax, color="#8e44ad")
            ax.set(title=plot_title, xlabel=x_col)

    elif chart_type == "Bar Plot":
        if y_col:
            y_num = pd.to_numeric(df[y_col], errors="coerce")
            valid = pd.DataFrame({x_col: df[x_col].astype(str), y_col: y_num}).dropna()
            if valid.empty:
                raise ValueError(
                    f"Y column '{y_col}' must be numeric to compare averages across '{x_col}'."
                )
            grouped = valid.groupby(x_col, as_index=False)[y_col].mean().head(20)
            sns.barplot(data=grouped, x=x_col, y=y_col, ax=ax, color="#e67e22")
            ax.set(title=plot_title, xlabel=x_col, ylabel=f"Mean of {y_col}")
        else:
            counts = df[x_col].dropna().astype(str).value_counts().head(20)
            if counts.empty:
                raise ValueError(f"Column '{x_col}' has no values to plot.")
            sns.barplot(x=counts.index, y=counts.values, ax=ax, color="#e67e22")
            ax.set(title=plot_title, xlabel=x_col, ylabel="Count")
        ax.tick_params(axis="x", rotation=30)

    else:
        raise ValueError(f"Unsupported chart type: {chart_type}")

    fig.tight_layout()
    return fig


def export_figure(fig, file_path):
    if fig is None:
        raise ValueError("No chart generated yet. Click 'Generate Chart' first.")

    _, ext = os.path.splitext(file_path)
    if ext.lower() not in ALLOWED_IMAGE_EXTS:
        raise ValueError("Unsupported file extension. Choose PNG, PDF, SVG, or JPG.")

    fig.savefig(file_path, dpi=300, bbox_inches="tight")
    if is_data_loaded():
        file_name = os.path.basename(file_path)
        audit_log.append(f"Exported visualization to '{file_name}'")