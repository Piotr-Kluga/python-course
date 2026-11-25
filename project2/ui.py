from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from logic import DataSession, create_figure, suggest_plot_title, export_figure

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


class DataStudioApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.session: DataSession | None = None

        self.title("Data Quality & Visualization Studio")
        self.geometry("1100x680")

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_sidebar()
        self._build_status_bar()
        self._build_workspace()

    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew")

        ctk.CTkLabel(
            self.sidebar, text="Data Studio", font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=(20, 15), padx=15)

        # File controls
        ctk.CTkButton(self.sidebar, text="Load CSV", command=self.load_csv).pack(
            pady=5, padx=15, fill="x"
        )

        # CSV Export controls (separator choice + save button)
        export_csv_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        export_csv_frame.pack(pady=5, padx=15, fill="x")

        self.csv_sep_selector = ctk.CTkSegmentedButton(
            export_csv_frame, values=[",", ";"], width=70
        )
        self.csv_sep_selector.set(",")
        self.csv_sep_selector.pack(side="left", padx=(0, 5))

        ctk.CTkButton(
            export_csv_frame, text="Export CSV", fg_color="#2980b9", command=self.export_csv
        ).pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            self.sidebar, text="Reset to Raw", fg_color="#7f8c8d", command=self.reset_data
        ).pack(pady=5, padx=15, fill="x")

        ctk.CTkLabel(self.sidebar, text="Inspect & Clean", font=ctk.CTkFont(weight="bold")).pack(
            pady=(20, 5), padx=15, anchor="w"
        )

        # Navigation / Action buttons
        nav_buttons = [
            ("Dataset Preview", self.show_preview_view),
            ("Missing Data", self.show_missing_view),
            ("Duplicates", self.show_duplicates_view),
            ("Ranges & Outliers", self.show_ranges_outliers_view),
            ("Visualizations", self.show_visualizations_view),
            ("Audit Log", self.show_audit_view),
        ]
        for label, cmd in nav_buttons:
            ctk.CTkButton(self.sidebar, text=label, anchor="w", command=cmd).pack(
                pady=4, padx=15, fill="x"
            )

    def _build_status_bar(self):
        self.status_bar = ctk.CTkFrame(self, height=40, corner_radius=0)
        self.status_bar.grid(row=0, column=1, sticky="ew", padx=10, pady=(10, 0))
        self.status_label = ctk.CTkLabel(self.status_bar, text="No dataset loaded.")
        self.status_label.pack(side="left", padx=15, pady=8)

    def _build_workspace(self):
        self.workspace = ctk.CTkFrame(self)
        self.workspace.grid(row=1, column=1, sticky="nsew", padx=10, pady=10)
        ctk.CTkLabel(
            self.workspace, text="Load a CSV file to begin.", font=ctk.CTkFont(size=16)
        ).pack(expand=True)

    def _clear_workspace(self):
        for widget in self.workspace.winfo_children():
            widget.destroy()

    def _require_session(self) -> bool:
        if self.session is None:
            messagebox.showwarning("No Data", "Please load a CSV file first.")
            return False
        return True

    def _update_status(self):
        if self.session is None:
            self.status_label.configure(text="No dataset loaded.")
            return
        s = self.session.get_summary()
        self.status_label.configure(
            text=(
                f"File: {self.session.filename}  |  Rows: {s['rows']}  |  "
                f"Cols: {s['cols']}  |  Missing Cells: {s['missing']}  |  Duplicates: {s['duplicates']}"
            )
        )

    def _render_table(self, parent, df: pd.DataFrame, max_rows: int = 100):
        """Reusable scrollable ttk.Treeview for dataset and diagnostic previews."""
        container = ctk.CTkFrame(parent)
        container.pack(fill="both", expand=True, padx=10, pady=10)

        tree = ttk.Treeview(container, columns=list(df.columns), show="headings")
        vsb = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(container, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        for col in df.columns:
            tree.heading(col, text=col)
            tree.column(col, width=120, anchor="w")

        for _, row in df.head(max_rows).iterrows():
            values = ["<NA>" if pd.isna(v) else str(v) for v in row]
            tree.insert("", "end", values=values)

        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

    # --- File Actions ---

    def load_csv(self):
        filepath = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not filepath:
            return
        try:
            self.session = DataSession.from_csv(Path(filepath))
            self._update_status()
            self.show_preview_view()
        except Exception as e:
            messagebox.showerror("Load Error", f"Could not load file:\n{e}")

    def reset_data(self):
        if not self._require_session():
            return
        self.session.reset()
        self._update_status()
        self.show_preview_view()

    # --- Views ---

    def show_preview_view(self, table_source: str = "Current Data"):
        if not self._require_session():
            return
        self._clear_workspace()

        s = self.session.get_before_after_summary()

        # Top Raw vs. Current comparison banner
        summary_bar = ctk.CTkFrame(self.workspace)
        summary_bar.pack(fill="x", padx=15, pady=(10, 5))
        ctk.CTkLabel(
            summary_bar,
            text=(
                f"Rows: {s['raw_rows']} → {s['cur_rows']}   |   "
                f"Cols: {s['raw_cols']} → {s['cur_cols']}   |   "
                f"Missing Cells: {s['raw_missing']} → {s['cur_missing']}   |   "
                f"Exact Duplicates: {s['raw_duplicates']} → {s['cur_duplicates']}"
            ),
            font=ctk.CTkFont(weight="bold"),
        ).pack(anchor="w", padx=12, pady=8)

        # Tabbed view for Data Table, Column Profile, and Descriptive Statistics
        tabview = ctk.CTkTabview(self.workspace)
        tabview.pack(fill="both", expand=True, padx=15, pady=(0, 10))

        tab_data = tabview.add("Data Table")
        tab_profile = tabview.add("Column Profile")
        tab_stats = tabview.add("Descriptive Statistics")

        # Tab 1: Raw vs. Current Data Table toggle
        top_controls = ctk.CTkFrame(tab_data, fg_color="transparent")
        top_controls.pack(fill="x", padx=10, pady=(5, 0))

        ctk.CTkLabel(top_controls, text="Dataset View (first 100 rows):").pack(side="left")
        source_switch = ctk.CTkSegmentedButton(
            top_controls,
            values=["Current Data", "Raw Data"],
            command=lambda val: self.show_preview_view(table_source=val),
        )
        source_switch.set(table_source)
        source_switch.pack(side="right")

        df_to_show = self.session.current if table_source == "Current Data" else self.session.raw
        self._render_table(tab_data, df_to_show, max_rows=100)

        # Tab 2: Column Profile (dtypes, missing count & %, unique count, sample values)
        self._render_table(tab_profile, self.session.get_column_profile(), max_rows=200)

        # Tab 3: Descriptive Statistics (describe)
        self._render_table(tab_stats, self.session.get_descriptive_stats(), max_rows=50)

    def show_missing_view(self):
        if not self._require_session():
            return
        self._clear_workspace()
        diag = self.session.get_missing_diagnostics()

        ctk.CTkLabel(
            self.workspace,
            text="Missing Data Diagnostics & Cleanup",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", padx=15, pady=(10, 5))

        # 1. Diagnostic Summary (Fully empty vs Partially empty)
        summary_frame = ctk.CTkFrame(self.workspace)
        summary_frame.pack(fill="x", padx=15, pady=5)

        col_details = (
            ", ".join(f"{c} ({cnt} / {pct}%)" for c, (cnt, pct) in diag["partial_empty_cols"].items())
            or "None"
        )
        info_text = (
            f"Fully empty rows: {diag['fully_empty_rows']}   |   "
            f"Partially empty rows: {diag['partial_empty_rows']}\n"
            f"Fully empty columns: {diag['fully_empty_cols'] or 'None'}\n"
            f"Partially empty columns: {col_details}"
        )
        ctk.CTkLabel(summary_frame, text=info_text, justify="left").pack(
            anchor="w", padx=12, pady=10
        )

        # 2. Cleanup Options Bar (Action buttons to be wired to logic.py next)
        options_frame = ctk.CTkFrame(self.workspace)
        options_frame.pack(fill="x", padx=15, pady=5)

        self.missing_strategy = ctk.CTkOptionMenu(
            options_frame,
            values=[
                "Drop fully empty rows",
                "Drop all rows with any missing",
                "Drop fully empty columns",
                "Fill numeric with Mean / text with 'unknown'",
                "Fill numeric with 0 / text with 'unknown'",
                "Fill numeric with Min",
                "Fill numeric with Max",
            ],
        )
        self.missing_strategy.pack(side="left", padx=10, pady=10)

        ctk.CTkButton(
            options_frame,
            text="Apply Selected Cleanup",
            fg_color="green",
            command=self._apply_missing_cleanup,
        ).pack(side="left", padx=10, pady=10)

        # 3. Preview of affected rows
        ctk.CTkLabel(
            self.workspace, text="Preview of Rows Containing Missing Values (up to 50):"
        ).pack(anchor="w", padx=15, pady=(10, 0))
        self._render_table(self.workspace, diag["affected_rows_preview"], max_rows=50)

    def show_audit_view(self):
        if not self._require_session():
            return
        self._clear_workspace()

        header = ctk.CTkFrame(self.workspace, fg_color="transparent")
        header.pack(fill="x", padx=15, pady=(10, 5))

        ctk.CTkLabel(
            header, text="Audit Log (Change History)", font=ctk.CTkFont(size=16, weight="bold")
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="Export Report (.md / .txt)",
            fg_color="#2980b9",
            command=self._export_audit_log,
        ).pack(side="right")

        textbox = ctk.CTkTextbox(self.workspace)
        textbox.pack(fill="both", expand=True, padx=15, pady=10)
        textbox.insert("1.0", "\n".join(f"{i}. {log}" for i, log in enumerate(self.session.audit_log, 1)))
        textbox.configure(state="disabled")

    def _export_audit_log(self):
        if not self._require_session():
            return
        base_name = Path(self.session.filename).stem if self.session.filename else "dataset"
        filepath = filedialog.asksaveasfilename(
            title="Export Audit Log Report",
            initialfile=f"audit_report_{base_name}.md",
            defaultextension=".md",
            filetypes=[
                ("Markdown Report (*.md)", "*.md"),
                ("Plain Text File (*.txt)", "*.txt"),
            ],
        )
        if not filepath:
            return
        try:
            self.session.export_audit_log(filepath)
            messagebox.showinfo("Export Successful", f"Audit log saved to:\n{filepath}")
        except Exception as e:
            messagebox.showerror("Export Error", f"Could not export audit log:\n{e}")

    def _show_placeholder(self, title: str):
        if not self._require_session():
            return
        self._clear_workspace()
        ctk.CTkLabel(
            self.workspace, text=f"{title} — Ready to implement", font=ctk.CTkFont(size=16)
        ).pack(expand=True)

    # --- DUPLICATES VIEW ---

    def show_duplicates_view(self):
        if not self._require_session():
            return
        self._clear_workspace()
        diag = self.session.get_duplicate_diagnostics()

        ctk.CTkLabel(
            self.workspace, text="Duplicates Diagnostics & Cleanup", font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=15, pady=(10, 5))

        summary = ctk.CTkFrame(self.workspace)
        summary.pack(fill="x", padx=15, pady=5)
        dup_cols_text = ", ".join(diag["dup_cols"]) if diag["dup_cols"] else "None"
        ctk.CTkLabel(
            summary,
            text=(
                f"Fully duplicated rows to remove: {diag['extra_dup_rows']} "
                f"(total rows involved: {diag['total_involved_rows']})\n"
                f"Fully duplicated columns: {dup_cols_text}"
            ),
            justify="left",
        ).pack(anchor="w", padx=12, pady=10)

        actions = ctk.CTkFrame(self.workspace)
        actions.pack(fill="x", padx=15, pady=5)

        ctk.CTkButton(
            actions, text="Drop Duplicated Rows", fg_color="green", command=self._apply_drop_dup_rows
        ).pack(side="left", padx=10, pady=10)

        ctk.CTkButton(
            actions, text="Drop Duplicated Columns", fg_color="#d35400", command=self._apply_drop_dup_cols
        ).pack(side="left", padx=10, pady=10)

        ctk.CTkLabel(self.workspace, text="Preview of Fully Duplicated Rows (up to 50):").pack(
            anchor="w", padx=15, pady=(10, 0)
        )
        self._render_table(self.workspace, diag["dup_rows_preview"], max_rows=50)

    def _apply_drop_dup_rows(self):
        removed = self.session.drop_duplicate_rows()
        self._update_status()
        messagebox.showinfo("Duplicates", f"Removed {removed} duplicated row(s).")
        self.show_duplicates_view()

    def _apply_drop_dup_cols(self):
        dropped = self.session.drop_duplicate_columns()
        self._update_status()
        msg = f"Removed columns: {', '.join(dropped)}" if dropped else "No duplicated columns found."
        messagebox.showinfo("Duplicates", msg)
        self.show_duplicates_view()

    # --- RANGES & OUTLIERS VIEW ---

    def show_ranges_outliers_view(self, selected_col: str | None = None):
        if not self._require_session():
            return
        self._clear_workspace()

        all_cols = list(self.session.current.columns)
        active_col = selected_col if selected_col in all_cols else all_cols[0]

        ctk.CTkLabel(
            self.workspace,
            text="Ranges & Outliers (Numeric IQR + Text One-Hot)",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", padx=15, pady=(10, 5))

        # 1. Overview table of all columns (Numeric + Alphabetical ranges)
        ranges_df = self.session.get_all_ranges()
        top_table_frame = ctk.CTkFrame(self.workspace, height=150)
        top_table_frame.pack(fill="x", padx=15, pady=5)
        top_table_frame.pack_propagate(False)
        self._render_table(top_table_frame, ranges_df, max_rows=50)

        # 2. Column selector
        col_bar = ctk.CTkFrame(self.workspace)
        col_bar.pack(fill="x", padx=15, pady=5)
        ctk.CTkLabel(col_bar, text="Target Column:").pack(side="left", padx=10, pady=8)
        self.range_col_menu = ctk.CTkOptionMenu(
            col_bar,
            values=all_cols,
            command=lambda c: self.show_ranges_outliers_view(selected_col=c),
        )
        self.range_col_menu.set(active_col)
        self.range_col_menu.pack(side="left", padx=5, pady=8)

        # 3. Range controls (Numeric or Alphabetical)
        range_bar = ctk.CTkFrame(self.workspace)
        range_bar.pack(fill="x", padx=15, pady=5)
        ctk.CTkLabel(range_bar, text="Range:").pack(side="left", padx=(10, 5), pady=8)
        self.min_entry = ctk.CTkEntry(range_bar, width=90, placeholder_text="Min (num/txt)")
        self.min_entry.pack(side="left", padx=4)
        self.max_entry = ctk.CTkEntry(range_bar, width=90, placeholder_text="Max (num/txt)")
        self.max_entry.pack(side="left", padx=4)

        self.range_mode = ctk.CTkOptionMenu(
            range_bar,
            values=["Collapse: Clip to range", "Collapse: Drop outside range", "Expand/Shrink: Rescale (numeric)"],
        )
        self.range_mode.pack(side="left", padx=8)
        ctk.CTkButton(range_bar, text="Apply Range", fg_color="green", command=self._apply_range).pack(
            side="left", padx=8
        )

        # 4. Outliers controls + Manual value entry
        out_diag = self.session.get_outlier_diagnostics(active_col)
        out_bar = ctk.CTkFrame(self.workspace)
        out_bar.pack(fill="x", padx=15, pady=5)
        ctk.CTkLabel(
            out_bar, text=f"Outliers [{out_diag['method']}]: {out_diag['count']}"
        ).pack(side="left", padx=10, pady=8)

        if out_diag["is_numeric"]:
            action_options = [
                "Delete outlier rows",
                "Set to current inlier max",
                "Set slightly over inlier max (+5%)",
                "Set to column mean",
                "Set to manual value",
            ]
        else:
            action_options = [
                "Delete outlier rows",
                "Set to most frequent (mode)",
                "Set to manual value",
            ]

        self.outlier_action = ctk.CTkOptionMenu(out_bar, values=action_options)
        self.outlier_action.pack(side="left", padx=6)

        self.manual_outlier_entry = ctk.CTkEntry(out_bar, width=110, placeholder_text="Manual value")
        self.manual_outlier_entry.pack(side="left", padx=6)

        ctk.CTkButton(
            out_bar, text="Apply Outlier Action", fg_color="#d35400", command=self._apply_outlier_action
        ).pack(side="left", padx=6)

        ctk.CTkLabel(self.workspace, text=f"Outlier Rows Preview for '{active_col}' (up to 50):").pack(
            anchor="w", padx=15, pady=(5, 0)
        )
        self._render_table(self.workspace, out_diag["outliers_preview"], max_rows=50)

    def _apply_range(self):
        col = self.range_col_menu.get()
        mode_map = {
            "Collapse: Clip to range": "clip",
            "Collapse: Drop outside range": "drop",
            "Expand/Shrink: Rescale (numeric)": "rescale",
        }
        try:
            affected = self.session.apply_range_rule(
                col, self.min_entry.get(), self.max_entry.get(), mode_map[self.range_mode.get()]
            )
            self._update_status()
            messagebox.showinfo("Range Updated", f"Applied to '{col}'. Affected records: {affected}")
            self.show_ranges_outliers_view(selected_col=col)
        except ValueError as e:
            messagebox.showerror("Invalid Range", str(e))

    def _apply_outlier_action(self):
        col = self.range_col_menu.get()
        action_map = {
            "Delete outlier rows": "delete",
            "Set to current inlier max": "to_max",
            "Set slightly over inlier max (+5%)": "over_max",
            "Set to column mean": "to_mean",
            "Set to most frequent (mode)": "to_mode",
            "Set to manual value": "manual",
        }
        try:
            affected = self.session.handle_outliers(
                col,
                action_map[self.outlier_action.get()],
                custom_value=self.manual_outlier_entry.get(),
            )
            self._update_status()
            messagebox.showinfo("Outliers Handled", f"Updated/removed {affected} outlier(s) in '{col}'.")
            self.show_ranges_outliers_view(selected_col=col)
        except ValueError as e:
            messagebox.showerror("Invalid Input", str(e))

    # --- VISUALIZATIONS VIEW ---

    def _export_chart(self):
        if self.current_fig is None:
            messagebox.showwarning("No Chart", "Please generate a chart first before exporting.")
            return

        safe_name = self.viz_title_entry.get().strip().replace(" ", "_") or "chart"
        filepath = filedialog.asksaveasfilename(
            title="Export Chart",
            initialfile=safe_name,
            defaultextension=".png",
            filetypes=[
                ("PNG Image (*.png)", "*.png"),
                ("PDF Document (*.pdf)", "*.pdf"),
                ("SVG Vector (*.svg)", "*.svg"),
                ("JPEG Image (*.jpg)", "*.jpg"),
            ],
        )
        if not filepath:
            return
        try:
            export_figure(self.current_fig, filepath, self.session)
            messagebox.showinfo("Export Successful", f"Chart saved to:\n{filepath}")
        except Exception as e:
            messagebox.showerror("Export Error", f"Could not export chart:\n{e}")

    def show_visualizations_view(self):
        if not self._require_session():
            return
        self._clear_workspace()
        self.current_fig = None
        self.current_canvas = None

        cols = list(self.session.current.columns)
        y_options = ["None"] + cols

        ctk.CTkLabel(
            self.workspace, text="Data Visualizations", font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=15, pady=(10, 5))

        # Row 1: Chart type & Column selectors
        ctrl_bar = ctk.CTkFrame(self.workspace)
        ctrl_bar.pack(fill="x", padx=15, pady=5)

        ctk.CTkLabel(ctrl_bar, text="Chart:").pack(side="left", padx=(10, 5), pady=8)
        self.chart_type_menu = ctk.CTkOptionMenu(
            ctrl_bar,
            values=["Histogram", "Scatter Plot", "Box Plot", "Bar Plot"],
            command=lambda _: self._update_suggested_title(),
        )
        self.chart_type_menu.pack(side="left", padx=5)

        ctk.CTkLabel(ctrl_bar, text="X Column:").pack(side="left", padx=(12, 5))
        self.viz_x_menu = ctk.CTkOptionMenu(
            ctrl_bar,
            values=cols,
            command=lambda _: self._update_suggested_title(),
        )
        self.viz_x_menu.pack(side="left", padx=5)

        ctk.CTkLabel(ctrl_bar, text="Y Column:").pack(side="left", padx=(12, 5))
        self.viz_y_menu = ctk.CTkOptionMenu(
            ctrl_bar,
            values=y_options,
            command=lambda _: self._update_suggested_title(),
        )
        self.viz_y_menu.set("None")
        self.viz_y_menu.pack(side="left", padx=5)

        # Row 2: Editable suggested title & Generate button
        title_bar = ctk.CTkFrame(self.workspace)
        title_bar.pack(fill="x", padx=15, pady=5)

        ctk.CTkLabel(title_bar, text="Chart Title:").pack(side="left", padx=(10, 5), pady=8)
        self.viz_title_entry = ctk.CTkEntry(title_bar, width=380)
        self.viz_title_entry.pack(side="left", padx=5, fill="x", expand=True)

        ctk.CTkButton(
            title_bar, text="Generate Chart", fg_color="green", command=self._render_chart
        ).pack(side="left", padx=(10, 5))

        ctk.CTkButton(
            title_bar, text="Export Chart", fg_color="#2980b9", command=self._export_chart
        ).pack(side="left", padx=(5, 10))

        # Plot area
        self.plot_container = ctk.CTkFrame(self.workspace)
        self.plot_container.pack(fill="both", expand=True, padx=15, pady=10)

        self._update_suggested_title()

    def _update_suggested_title(self):
        suggestion = suggest_plot_title(
            self.chart_type_menu.get(),
            self.viz_x_menu.get(),
            self.viz_y_menu.get(),
        )
        self.viz_title_entry.delete(0, "end")
        self.viz_title_entry.insert(0, suggestion)

    def _render_chart(self):
        try:
            fig = create_figure(
                self.session,
                chart_type=self.chart_type_menu.get(),
                x_col=self.viz_x_menu.get(),
                y_col=self.viz_y_menu.get(),
                title=self.viz_title_entry.get(),
            )
        except ValueError as e:
            messagebox.showerror("Cannot Create Chart", str(e))
            return

        # Cleanly remove previous canvas before embedding the new one
        if self.current_canvas is not None:
            self.current_canvas.get_tk_widget().destroy()

        self.current_fig = fig
        self.current_canvas = FigureCanvasTkAgg(fig, master=self.plot_container)
        self.current_canvas.draw()
        self.current_canvas.get_tk_widget().pack(fill="both", expand=True, padx=5, pady=5)

    def _apply_missing_cleanup(self):
        strategy_map = {
            "Drop fully empty rows": "drop_empty_rows",
            "Drop all rows with any missing": "drop_any_missing_rows",
            "Drop fully empty columns": "drop_empty_cols",
            "Fill numeric with Mean / text with 'unknown'": "fill_mean",
            "Fill numeric with 0 / text with 'unknown'": "fill_const",
            "Fill numeric with Min": "fill_min",
            "Fill numeric with Max": "fill_max",
        }
        try:
            strategy_key = strategy_map[self.missing_strategy.get()]
            result_msg = self.session.handle_missing_data(strategy_key)
            self._update_status()
            messagebox.showinfo("Missing Data Cleanup", result_msg)
            self.show_missing_view()
        except Exception as e:
            messagebox.showerror("Cleanup Error", str(e))

    # --- Export ---

    def export_csv(self):
        if not self._require_session():
            return
        sep = self.csv_sep_selector.get()
        filepath = filedialog.asksaveasfilename(
            title="Export Cleaned CSV",
            initialfile=f"cleaned_{self.session.filename or 'data.csv'}",
            defaultextension=".csv",
            filetypes=[("CSV files (*.csv)", "*.csv")],
        )
        if not filepath:
            return
        try:
            self.session.export_csv(filepath, sep=sep)
            messagebox.showinfo("Export Successful", f"Saved CSV with '{sep}' separator to:\n{filepath}")
        except Exception as e:
            messagebox.showerror("Export Error", f"Could not export CSV:\n{e}")