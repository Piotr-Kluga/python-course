from dataclasses import dataclass, field
from pathlib import Path
import pandas as pd
from matplotlib.figure import Figure
import seaborn as sns
from datetime import datetime


@dataclass
class DataSession:
    raw: pd.DataFrame
    current: pd.DataFrame = field(init=False)
    audit_log: list[str] = field(default_factory=list)
    filename: str = ""

    def __post_init__(self) -> None:
        self.current = self.raw.copy(deep=True)

    @classmethod
    def from_csv(cls, path: Path) -> "DataSession":
        try:
            frame = pd.read_csv(path, sep=None, engine="python")
        except UnicodeDecodeError:
            frame = pd.read_csv(path, sep=None, engine="python", encoding="latin1")
        if frame.empty:
            raise ValueError("The selected CSV file contains no records.")
        session = cls(raw=frame, filename=path.name)
        session.audit_log.append(f"Loaded '{path.name}' ({len(frame)} rows, {len(frame.columns)} cols)")
        return session

    def reset(self) -> None:
        self.current = self.raw.copy(deep=True)
        self.audit_log.append("Reset dataset to raw state.")

    def get_summary(self) -> dict:
        return {
            "rows": len(self.current),
            "cols": len(self.current.columns),
            "missing": int(self.current.isna().sum().sum()),
            "duplicates": int(self.current.duplicated().sum()),
        }

    def get_missing_diagnostics(self) -> dict:
        """Returns fully empty vs partially empty rows and columns for UI preview."""
        df = self.current
        col_missing = df.isna().sum()
        row_missing = df.isna().sum(axis=1)

        fully_empty_cols = col_missing[col_missing == len(df)].index.tolist()
        partial_empty_cols = {
            col: (int(cnt), round(cnt / len(df) * 100, 1))
            for col, cnt in col_missing.items()
            if 0 < cnt < len(df)
        }

        fully_empty_rows = int((row_missing == len(df.columns)).sum())
        partial_empty_rows = int(((row_missing > 0) & (row_missing < len(df.columns))).sum())

        return {
            "fully_empty_cols": fully_empty_cols,
            "partial_empty_cols": partial_empty_cols,
            "fully_empty_rows": fully_empty_rows,
            "partial_empty_rows": partial_empty_rows,
            "affected_rows_preview": df[row_missing > 0].head(50),
        }
    
    # --- DUPLICATES (Paired adjacent rows) ---

    def get_duplicate_diagnostics(self) -> dict:
        df = self.current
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
            "dup_rows_preview": dup_rows.head(50),
            "dup_cols": dup_cols,
        }

    # --- MISSING DATA CLEANUP ---

    def handle_missing_data(self, strategy: str) -> str:
        df = self.current
        before_rows, before_cols = df.shape
        before_missing = int(df.isna().sum().sum())

        if before_missing == 0:
            return "No missing values to clean."

        num_cols = df.select_dtypes(include="number").columns.tolist()
        obj_cols = df.select_dtypes(exclude="number").columns.tolist()

        if strategy == "drop_empty_rows":
            self.current = df.dropna(how="all").copy()
            removed = before_rows - len(self.current)
            msg = f"Dropped fully empty rows: {removed} removed (rows: {before_rows} -> {len(self.current)})"

        elif strategy == "drop_any_missing_rows":
            self.current = df.dropna(how="any").copy()
            removed = before_rows - len(self.current)
            msg = f"Dropped rows with any missing value: {removed} removed (rows: {before_rows} -> {len(self.current)})"

        elif strategy == "drop_empty_cols":
            self.current = df.dropna(axis=1, how="all").copy()
            removed = before_cols - len(self.current.columns)
            msg = f"Dropped fully empty columns: {removed} removed (cols: {before_cols} -> {len(self.current.columns)})"

        elif strategy == "fill_mean":
            updated = df.copy()
            for col in num_cols:
                if updated[col].isna().any():
                    updated[col] = updated[col].fillna(updated[col].mean())
            updated[obj_cols] = updated[obj_cols].fillna("unknown")
            self.current = updated
            filled = before_missing - int(self.current.isna().sum().sum())
            msg = f"Filled {filled} missing cells (numeric: Mean, text: 'unknown')"

        elif strategy == "fill_const":
            updated = df.copy()
            updated[num_cols] = updated[num_cols].fillna(0)
            updated[obj_cols] = updated[obj_cols].fillna("unknown")
            self.current = updated
            filled = before_missing - int(self.current.isna().sum().sum())
            msg = f"Filled {filled} missing cells (numeric: 0, text: 'unknown')"

        elif strategy == "fill_min":
            updated = df.copy()
            for col in num_cols:
                if updated[col].isna().any():
                    updated[col] = updated[col].fillna(updated[col].min())
            updated[obj_cols] = updated[obj_cols].fillna("unknown")
            self.current = updated
            filled = before_missing - int(self.current.isna().sum().sum())
            msg = f"Filled {filled} missing cells (numeric: Min, text: 'unknown')"

        elif strategy == "fill_max":
            updated = df.copy()
            for col in num_cols:
                if updated[col].isna().any():
                    updated[col] = updated[col].fillna(updated[col].max())
            updated[obj_cols] = updated[obj_cols].fillna("unknown")
            self.current = updated
            filled = before_missing - int(self.current.isna().sum().sum())
            msg = f"Filled {filled} missing cells (numeric: Max, text: 'unknown')"

        else:
            raise ValueError(f"Unknown missing-data strategy: {strategy}")

        self.audit_log.append(msg)
        return msg

    # --- DUPLICATES CLEANUP ---

    def drop_duplicate_rows(self) -> int:
        before = len(self.current)
        self.current = self.current.drop_duplicates().copy()
        removed = before - len(self.current)
        self.audit_log.append(
            f"Dropped fully duplicated rows: {removed} removed (rows: {before} -> {len(self.current)})"
        )
        return removed

    def drop_duplicate_columns(self) -> list[str]:
        dup_col_mask = self.current.T.duplicated(keep="first")
        dropped = self.current.columns[dup_col_mask].tolist()
        if dropped:
            self.current = self.current.loc[:, ~dup_col_mask].copy()
            self.audit_log.append(
                f"Dropped fully duplicated columns ({len(dropped)}): {', '.join(dropped)}"
            )
        return dropped


    # --- RANGES & OUTLIERS (Numeric + Text) ---

    def iqr_mask(self, column: str, factor: float = 1.5) -> pd.Series:
        values = pd.to_numeric(self.current[column], errors="coerce")
        q1, q3 = values.quantile([0.25, 0.75])
        iqr = q3 - q1
        if pd.isna(iqr) or iqr == 0:
            return pd.Series(False, index=self.current.index)
        return (values < q1 - factor * iqr) | (values > q3 + factor * iqr)

    def is_numeric_column(self, column: str) -> bool:
        return pd.api.types.is_numeric_dtype(self.current[column])

    def get_all_ranges(self) -> pd.DataFrame:
        rows = []
        for col in self.current.columns:
            if self.is_numeric_column(col):
                s = pd.to_numeric(self.current[col], errors="coerce").dropna()
                out_cnt = int(self.iqr_mask(col).sum())
                rows.append({
                    "Column": col,
                    "Type": "Numeric",
                    "Min": round(float(s.min()), 4) if not s.empty else None,
                    "Max": round(float(s.max()), 4) if not s.empty else None,
                    "Mean / Mode": round(float(s.mean()), 4) if not s.empty else None,
                    "Outliers": out_cnt,
                })
            else:
                s = self.current[col].dropna().astype(str)
                out_cnt = int(self.text_outlier_mask(col).sum())
                mode_val = s.mode().iloc[0] if not s.empty else None
                rows.append({
                    "Column": col,
                    "Type": "Text",
                    "Min": str(s.min()) if not s.empty else None,   # Alphabetical min
                    "Max": str(s.max()) if not s.empty else None,   # Alphabetical max
                    "Mean / Mode": mode_val,
                    "Outliers": out_cnt,
                })
        return pd.DataFrame(rows)

    def apply_range_rule(self, column: str, new_min: str, new_max: str, mode: str) -> int:
        if self.is_numeric_column(column):
            lo, hi = float(new_min), float(new_max)
            if lo >= hi:
                raise ValueError("New Min must be strictly less than New Max.")
            s = pd.to_numeric(self.current[column], errors="coerce")

            if mode == "clip":
                affected = int(((s < lo) | (s > hi)).sum())
                self.current[column] = s.clip(lower=lo, upper=hi)
                self.audit_log.append(f"Range clip on '{column}' to [{lo}, {hi}]: {affected} values clamped")
                return affected
            elif mode == "drop":
                mask = (s >= lo) & (s <= hi)
                before = len(self.current)
                self.current = self.current[mask | s.isna()].copy()
                removed = before - len(self.current)
                self.audit_log.append(f"Range drop on '{column}' outside [{lo}, {hi}]: {removed} rows removed")
                return removed
            elif mode == "rescale":
                cur_min, cur_max = float(s.min()), float(s.max())
                if cur_min == cur_max:
                    raise ValueError(f"Column '{column}' is constant ({cur_min}) and cannot be rescaled.")
                self.current[column] = lo + (s - cur_min) * (hi - lo) / (cur_max - cur_min)
                affected = int(s.notna().sum())
                self.audit_log.append(f"Rescaled '{column}' to [{lo}, {hi}] ({affected} values)")
                return affected
        else:
            # Alphabetical range for text columns
            lo, hi = str(new_min).strip(), str(new_max).strip()
            if lo > hi:
                raise ValueError("Alphabetical Min must come before or equal Alphabetical Max.")
            s = self.current[column].astype(str)
            valid_mask = self.current[column].notna()

            if mode == "clip":
                below = valid_mask & (s < lo)
                above = valid_mask & (s > hi)
                affected = int((below | above).sum())
                self.current.loc[below, column] = lo
                self.current.loc[above, column] = hi
                self.audit_log.append(f"Alphabetical clip on '{column}' to ['{lo}', '{hi}']: {affected} values clamped")
                return affected
            elif mode == "drop":
                keep = (~valid_mask) | ((s >= lo) & (s <= hi))
                before = len(self.current)
                self.current = self.current[keep].copy()
                removed = before - len(self.current)
                self.audit_log.append(f"Alphabetical drop on '{column}' outside ['{lo}', '{hi}']: {removed} rows removed")
                return removed
            elif mode == "rescale":
                raise ValueError("Rescaling is only supported for numeric columns.")

        raise ValueError(f"Unknown range mode: {mode}")

    def text_outlier_mask(self, column: str, min_freq_pct: float = 0.05) -> pd.Series:
        """Uses one-hot encoding to flag rare categories (below min_freq_pct of non-null rows)."""
        s = self.current[column]
        non_null_count = int(s.notna().sum())
        if non_null_count == 0:
            return pd.Series(False, index=self.current.index)

        one_hot = pd.get_dummies(s, dummy_na=False)
        counts = one_hot.sum(axis=0)

        # Avoid flagging every row in unique-ID columns where all counts are 1
        if counts.empty or counts.max() <= 1:
            return pd.Series(False, index=self.current.index)

        rare_categories = counts[(counts / non_null_count) < min_freq_pct].index
        return s.isin(rare_categories)

    def get_outlier_diagnostics(self, column: str, factor: float = 1.5) -> dict:
        if self.is_numeric_column(column):
            mask = self.iqr_mask(column, factor)
            method = f"IQR ({factor}x)"
        else:
            mask = self.text_outlier_mask(column)
            method = "One-Hot Rare Category (<5%)"

        return {
            "count": int(mask.sum()),
            "method": method,
            "is_numeric": self.is_numeric_column(column),
            "outliers_preview": self.current[mask].head(50),
        }

    def handle_outliers(
        self,
        column: str,
        action: str,
        custom_value: str | None = None,
        factor: float = 1.5,
    ) -> int:
        is_num = self.is_numeric_column(column)
        mask = self.iqr_mask(column, factor) if is_num else self.text_outlier_mask(column)
        count = int(mask.sum())
        if count == 0:
            return 0

        if action == "delete":
            self.current = self.current[~mask].copy()
            self.audit_log.append(f"Outliers on '{column}': deleted {count} rows")
            return count

        if action == "manual":
            if custom_value is None or str(custom_value).strip() == "":
                raise ValueError("Please enter a manual replacement value.")
            target = float(custom_value) if is_num else str(custom_value)
            self.current.loc[mask, column] = target
            self.audit_log.append(f"Outliers on '{column}': manually set {count} values to '{target}'")
            return count

        if is_num:
            values = pd.to_numeric(self.current[column], errors="coerce")
            inliers = values[~mask].dropna()
            if action == "to_max":
                target = float(inliers.max())
            elif action == "over_max":
                span = float(inliers.max() - inliers.min())
                target = float(inliers.max() + (0.05 * span if span > 0 else abs(inliers.max()) * 0.05))
            elif action == "to_mean":
                target = float(inliers.mean())
            else:
                raise ValueError(f"Unsupported numeric outlier action: {action}")
            self.current.loc[mask, column] = target
            self.audit_log.append(f"Outliers on '{column}': set {count} values ({action}) to {target:.4f}")
        else:
            inliers = self.current.loc[~mask, column].dropna()
            if action == "to_mode" and not inliers.empty:
                target = inliers.mode().iloc[0]
                self.current.loc[mask, column] = target
                self.audit_log.append(f"Outliers on '{column}': set {count} rare values to mode '{target}'")
            else:
                raise ValueError(f"Unsupported text outlier action: {action}")

        return count

    # --- EXPORT ---

    def export_csv(self, filepath: str | Path, sep: str = ",") -> None:
        if sep not in {",", ";"}:
            raise ValueError("Unsupported CSV separator. Please choose ',' or ';'.")
        path = Path(filepath)
        self.current.to_csv(path, sep=sep, index=False, encoding="utf-8")
        self.audit_log.append(
            f"Exported cleaned CSV to '{path.name}' (separator: '{sep}', rows: {len(self.current)})"
        )


    # --- DATA PROFILE & STATISTICS ---

    def get_before_after_summary(self) -> dict:
        return {
            "raw_rows": len(self.raw),
            "cur_rows": len(self.current),
            "raw_cols": len(self.raw.columns),
            "cur_cols": len(self.current.columns),
            "raw_missing": int(self.raw.isna().sum().sum()),
            "cur_missing": int(self.current.isna().sum().sum()),
            "raw_duplicates": int(self.raw.duplicated().sum()),
            "cur_duplicates": int(self.current.duplicated().sum()),
        }

    def get_column_profile(self) -> pd.DataFrame:
        df = self.current
        total_rows = len(df)
        rows = []
        for col in df.columns:
            s = df[col]
            missing_cnt = int(s.isna().sum())
            missing_pct = round((missing_cnt / total_rows) * 100, 2) if total_rows > 0 else 0.0
            samples = ", ".join(str(v) for v in s.dropna().unique()[:3]) or "—"
            rows.append({
                "Column": col,
                "Type": str(s.dtype),
                "Non-Null": int(s.notna().sum()),
                "Missing": missing_cnt,
                "Missing %": f"{missing_pct}%",
                "Unique": int(s.nunique(dropna=True)),
                "Sample Values": samples,
            })
        return pd.DataFrame(rows)

    def get_descriptive_stats(self) -> pd.DataFrame:
        stats = self.current.describe(include="all").round(4)
        stats.insert(0, "Statistic", stats.index)
        return stats.reset_index(drop=True)

    # --- AUDIT LOG EXPORT (.txt / .md) ---

    def export_audit_log(self, filepath: str | Path) -> None:
        path = Path(filepath)
        ext = path.suffix.lower()
        if ext not in {".txt", ".md"}:
            raise ValueError("Unsupported report format. Please choose .txt or .md.")

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        summary = self.get_before_after_summary()

        if ext == ".md":
            lines = [
                "# Data Quality & Cleaning Audit Report",
                "",
                f"- **Source File:** `{self.filename}`",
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
            for idx, entry in enumerate(self.audit_log, start=1):
                lines.append(f"{idx}. {entry}")
        else:
            lines = [
                "DATA QUALITY & CLEANING AUDIT REPORT",
                "=" * 42,
                f"Source File : {self.filename}",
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
            for idx, entry in enumerate(self.audit_log, start=1):
                lines.append(f"{idx}. {entry}")

        path.write_text("\n".join(lines) + "\n", encoding="utf-8")



# --- Visualization ---

def suggest_plot_title(chart_type: str, x_col: str, y_col: str | None = None) -> str:
    if chart_type == "Histogram":
        return f"Distribution of {x_col}"
    if chart_type == "Scatter Plot":
        return f"{x_col} vs {y_col}"
    if chart_type == "Box Plot":
        return f"Distribution of {y_col} by {x_col}" if y_col and y_col != "None" else f"Box Plot of {x_col}"
    if chart_type == "Bar Plot":
        return f"Average {y_col} by {x_col}" if y_col and y_col != "None" else f"Count of {x_col}"
    return f"{chart_type}: {x_col}"


def create_figure(
    session: DataSession,
    chart_type: str,
    x_col: str,
    y_col: str | None = None,
    title: str | None = None,
) -> Figure:
    df = session.current
    if x_col not in df.columns:
        raise ValueError("Please select a valid X column.")

    y_col = None if (not y_col or y_col == "None") else y_col
    plot_title = title.strip() if title and title.strip() else suggest_plot_title(chart_type, x_col, y_col)

    fig = Figure(figsize=(7.5, 4.5), dpi=100)
    ax = fig.add_subplot(111)

    if chart_type == "Histogram":
        data = pd.to_numeric(df[x_col], errors="coerce").dropna()
        if data.empty:
            raise ValueError(f"Column '{x_col}' is not numeric and cannot be plotted as a histogram.")
        if data.nunique() <= 1:
            raise ValueError(f"Column '{x_col}' has a constant value ({data.iloc[0]}). Histogram blocked.")
        sns.histplot(data, bins="auto", kde=True, ax=ax, color="#2980b9")
        ax.set(title=plot_title, xlabel=x_col, ylabel="Count")

    elif chart_type == "Scatter Plot":
        if not y_col or y_col not in df.columns:
            raise ValueError("Scatter Plot requires both X and Y numeric columns.")
        x_num = pd.to_numeric(df[x_col], errors="coerce")
        y_num = pd.to_numeric(df[y_col], errors="coerce")
        valid = pd.DataFrame({x_col: x_num, y_col: y_num}).dropna()
        if valid.empty:
            raise ValueError("Selected columns do not contain enough numeric pairs for a scatter plot.")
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
                raise ValueError(f"Y column '{y_col}' must be numeric and non-constant for a box plot.")
            sns.boxplot(data=valid, x=x_col, y=y_col, ax=ax)
            ax.set(title=plot_title, xlabel=x_col, ylabel=y_col)
            ax.tick_params(axis="x", rotation=30)
        else:
            x_num = pd.to_numeric(df[x_col], errors="coerce").dropna()
            if x_num.empty or x_num.nunique() <= 1:
                raise ValueError(f"Column '{x_col}' must be numeric and non-constant for a box plot.")
            sns.boxplot(x=x_num, ax=ax, color="#8e44ad")
            ax.set(title=plot_title, xlabel=x_col)

    elif chart_type == "Bar Plot":
        if y_col:
            y_num = pd.to_numeric(df[y_col], errors="coerce")
            valid = pd.DataFrame({x_col: df[x_col].astype(str), y_col: y_num}).dropna()
            if valid.empty:
                raise ValueError(f"Y column '{y_col}' must be numeric to compare averages across '{x_col}'.")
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

def export_figure(fig: Figure | None, filepath: str | Path, session: DataSession | None = None) -> None:
    if fig is None:
        raise ValueError("No chart generated yet. Click 'Generate Chart' first.")
    path = Path(filepath)
    allowed_exts = {".png", ".pdf", ".svg", ".jpg", ".jpeg"}
    if path.suffix.lower() not in allowed_exts:
        raise ValueError("Unsupported file extension. Choose PNG, PDF, SVG, or JPG.")

    fig.savefig(path, dpi=300, bbox_inches="tight")
    if session is not None:
        session.audit_log.append(f"Exported visualization to '{path.name}'")