import os
from tkinter import filedialog, ttk
import customtkinter as ctk
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import logic

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.geometry("1100x680")
app.minsize(900, 600)
app.title("Data Quality & Visualization Studio")

app.grid_columnconfigure(1, weight=1)
app.grid_rowconfigure(1, weight=1)

# Dynamic widget and chart references updated by views
current_fig = None
current_canvas = None
missing_strategy = None
range_col_menu = None
min_entry = None
max_entry = None
range_mode = None
outlier_action = None
manual_outlier_entry = None
chart_type_menu = None
viz_x_menu = None
viz_y_menu = None
viz_title_entry = None
plot_container = None

sidebar = ctk.CTkFrame(app, width=220, corner_radius=0)
sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew")

status_bar = ctk.CTkFrame(app, height=40, corner_radius=0)
status_bar.grid(row=0, column=1, sticky="ew", padx=10, pady=(10, 0))

workspace = ctk.CTkFrame(app)
workspace.grid(row=1, column=1, sticky="nsew", padx=10, pady=10)


def show_popup(title="Notice", message="Message", show_cancel=False):
    """
    Shows a modal popup and blocks execution until resolved.

    Returns:
        bool: True if 'Yes'/'OK' clicked, False if 'No' or closed via 'X'.
    """
    popup = ctk.CTkToplevel(app)
    popup.title(title)
    popup.geometry("380x180")
    popup.resizable(False, False)

    # Center popup relative to parent window
    popup.transient(app)
    popup.grab_set()

    # Default to False (handles closing with 'X' button or Alt+F4)
    result = {"value": False}

    def on_confirm():
        result["value"] = True
        popup.destroy()

    def on_cancel():
        result["value"] = False
        popup.destroy()

    # Route window close (X button) through the cancel logic
    popup.protocol("WM_DELETE_WINDOW", on_cancel)

    label = ctk.CTkLabel(popup, text=message, font=("Arial", 14), wraplength=340)
    label.pack(pady=(25, 20), padx=15)

    btn_frame = ctk.CTkFrame(popup, fg_color="transparent")
    btn_frame.pack(pady=5)

    if show_cancel:
        yes_btn = ctk.CTkButton(btn_frame, text="Yes", width=90, command=on_confirm)
        yes_btn.pack(side="left", padx=10)

        no_btn = ctk.CTkButton(
            btn_frame,
            text="No",
            width=90,
            fg_color="gray",
            hover_color="#555555",
            command=on_cancel,
        )
        no_btn.pack(side="left", padx=10)
    else:
        ok_btn = ctk.CTkButton(btn_frame, text="OK", width=90, command=on_confirm)
        ok_btn.pack()

    # Pauses the caller until popup is destroyed
    app.wait_window(popup)
    return result["value"]


def clear_workspace():
    """Remove existing widgets before rendering a new view."""
    for widget in workspace.winfo_children():
        widget.destroy()


def require_data() -> bool:
    if not logic.is_data_loaded():
        show_popup(title="No Data", message="Please load a CSV file first.")
        return False
    return True


def update_status():
    if not logic.is_data_loaded():
        status_label.configure(text="No dataset loaded.")
        return
    s = logic.get_summary()
    status_label.configure(
        text=(
            f"File: {logic.current_filename}  |  Rows: {s['rows']}  |  "
            f"Cols: {s['cols']}  |  Missing Cells: {s['missing']}  |  Duplicates: {s['duplicates']}"
        )
    )


def render_table(parent, df, max_rows=100):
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


def load_csv():
    file_path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
    if not file_path:
        return
    if not os.access(file_path, os.R_OK):
        show_popup(title="Load Error", message="Can't read this file.")
        return
    try:
        logic.load_csv_file(file_path)
        update_status()
        show_preview_view()
    except Exception as e:
        show_popup(title="Load Error", message=f"Could not load file:\n{e}")


def reset_data():
    if not require_data():
        return
    logic.reset_data()
    update_status()
    show_preview_view()


def export_csv():
    if not require_data():
        return
    sep = csv_sep_selector.get()
    default_name = f"cleaned_{logic.current_filename or 'data.csv'}"
    file_path = filedialog.asksaveasfilename(
        title="Export Cleaned CSV",
        initialfile=default_name,
        defaultextension=".csv",
        filetypes=[("CSV files (*.csv)", "*.csv")],
    )
    if not file_path:
        return
    try:
        logic.export_csv(file_path, sep=sep)
        show_popup(
            title="Export Successful",
            message=f"Saved CSV with '{sep}' separator to:\n{file_path}",
        )
    except Exception as e:
        show_popup(title="Export Error", message=f"Could not export CSV:\n{e}")


def show_preview_view(table_source="Current Data"):
    if not require_data():
        return
    clear_workspace()

    s = logic.get_before_after_summary()

    # Top Raw vs. Current comparison banner
    summary_bar = ctk.CTkFrame(workspace)
    summary_bar.pack(fill="x", padx=15, pady=(10, 5))
    ctk.CTkLabel(
        summary_bar,
        text=(
            f"Rows: {s['raw_rows']} -> {s['cur_rows']}   |   "
            f"Cols: {s['raw_cols']} -> {s['cur_cols']}   |   "
            f"Missing Cells: {s['raw_missing']} -> {s['cur_missing']}   |   "
            f"Exact Duplicates: {s['raw_duplicates']} -> {s['cur_duplicates']}"
        ),
        font=("Arial", 13, "bold"),
    ).pack(anchor="w", padx=12, pady=8)

    # Tabbed view for Data Table, Column Profile, and Descriptive Statistics
    tabview = ctk.CTkTabview(workspace)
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
        command=lambda val: show_preview_view(table_source=val),
    )
    source_switch.set(table_source)
    source_switch.pack(side="right")

    df_to_show = logic.current_df if table_source == "Current Data" else logic.raw_df
    render_table(tab_data, df_to_show, max_rows=100)

    # Tab 2: Column Profile
    render_table(tab_profile, logic.get_column_profile(), max_rows=200)

    # Tab 3: Descriptive Statistics
    render_table(tab_stats, logic.get_descriptive_stats(), max_rows=50)


def apply_missing_cleanup():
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
        strategy_key = strategy_map[missing_strategy.get()]
        result_msg = logic.handle_missing_data(strategy_key)
        update_status()
        show_popup(title="Missing Data Cleanup", message=result_msg)
        show_missing_view()
    except Exception as e:
        show_popup(title="Cleanup Error", message=str(e))


def show_missing_view():
    global missing_strategy

    if not require_data():
        return
    clear_workspace()
    diag = logic.get_missing_diagnostics()

    ctk.CTkLabel(
        workspace,
        text="Missing Data Diagnostics & Cleanup",
        font=("Arial", 16, "bold"),
    ).pack(anchor="w", padx=15, pady=(10, 5))

    # 1. Diagnostic Summary
    summary_frame = ctk.CTkFrame(workspace)
    summary_frame.pack(fill="x", padx=15, pady=5)

    col_parts = []
    for c, (cnt, pct) in diag["partial_empty_cols"].items():
        col_parts.append(f"{c} ({cnt} / {pct}%)")
    col_details = ", ".join(col_parts) or "None"

    info_text = (
        f"Fully empty rows: {diag['fully_empty_rows']}   |   "
        f"Partially empty rows: {diag['partial_empty_rows']}\n"
        f"Fully empty columns: {diag['fully_empty_cols'] or 'None'}\n"
        f"Partially empty columns: {col_details}"
    )
    ctk.CTkLabel(summary_frame, text=info_text, justify="left").pack(
        anchor="w", padx=12, pady=10
    )

    # 2. Cleanup Options Bar
    options_frame = ctk.CTkFrame(workspace)
    options_frame.pack(fill="x", padx=15, pady=5)

    missing_strategy = ctk.CTkOptionMenu(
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
    missing_strategy.pack(side="left", padx=10, pady=10)

    ctk.CTkButton(
        options_frame,
        text="Apply Selected Cleanup",
        fg_color="green",
        command=apply_missing_cleanup,
    ).pack(side="left", padx=10, pady=10)

    # 3. Preview of affected rows
    ctk.CTkLabel(
        workspace, text="Preview of Rows Containing Missing Values (up to 50):"
    ).pack(anchor="w", padx=15, pady=(10, 0))
    render_table(workspace, diag["affected_rows_preview"], max_rows=50)


def apply_drop_dup_rows():
    removed = logic.drop_duplicate_rows()
    update_status()
    show_popup(title="Duplicates", message=f"Removed {removed} duplicated row(s).")
    show_duplicates_view()


def apply_drop_dup_cols():
    dropped = logic.drop_duplicate_columns()
    update_status()
    if dropped:
        msg = f"Removed columns: {', '.join(dropped)}"
    else:
        msg = "No duplicated columns found."
    show_popup(title="Duplicates", message=msg)
    show_duplicates_view()


def show_duplicates_view():
    if not require_data():
        return
    clear_workspace()
    diag = logic.get_duplicate_diagnostics()

    ctk.CTkLabel(
        workspace,
        text="Duplicates Diagnostics & Cleanup",
        font=("Arial", 16, "bold"),
    ).pack(anchor="w", padx=15, pady=(10, 5))

    summary = ctk.CTkFrame(workspace)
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

    actions = ctk.CTkFrame(workspace)
    actions.pack(fill="x", padx=15, pady=5)

    ctk.CTkButton(
        actions,
        text="Drop Duplicated Rows",
        fg_color="green",
        command=apply_drop_dup_rows,
    ).pack(side="left", padx=10, pady=10)

    ctk.CTkButton(
        actions,
        text="Drop Duplicated Columns",
        fg_color="#d35400",
        command=apply_drop_dup_cols,
    ).pack(side="left", padx=10, pady=10)

    ctk.CTkLabel(workspace, text="Preview of Fully Duplicated Rows (up to 50):").pack(
        anchor="w", padx=15, pady=(10, 0)
    )
    render_table(workspace, diag["dup_rows_preview"], max_rows=50)


def apply_range():
    col = range_col_menu.get()
    mode_map = {
        "Collapse: Clip to range": "clip",
        "Collapse: Drop outside range": "drop",
        "Expand/Shrink: Rescale (numeric)": "rescale",
    }
    try:
        affected = logic.apply_range_rule(
            col, min_entry.get(), max_entry.get(), mode_map[range_mode.get()]
        )
        update_status()
        show_popup(
            title="Range Updated",
            message=f"Applied to '{col}'. Affected records: {affected}",
        )
        show_ranges_outliers_view(selected_col=col)
    except ValueError as e:
        show_popup(title="Invalid Range", message=str(e))


def apply_outlier_action():
    col = range_col_menu.get()
    action_map = {
        "Delete outlier rows": "delete",
        "Set to current inlier max": "to_max",
        "Set slightly over inlier max (+5%)": "over_max",
        "Set to column mean": "to_mean",
        "Set to most frequent (mode)": "to_mode",
        "Set to manual value": "manual",
    }
    try:
        affected = logic.handle_outliers(
            col,
            action_map[outlier_action.get()],
            custom_value=manual_outlier_entry.get(),
        )
        update_status()
        show_popup(
            title="Outliers Handled",
            message=f"Updated/removed {affected} outlier(s) in '{col}'.",
        )
        show_ranges_outliers_view(selected_col=col)
    except ValueError as e:
        show_popup(title="Invalid Input", message=str(e))


def show_ranges_outliers_view(selected_col=None):
    global range_col_menu, min_entry, max_entry, range_mode
    global outlier_action, manual_outlier_entry

    if not require_data():
        return
    clear_workspace()

    all_cols = list(logic.current_df.columns)
    if not all_cols:
        ctk.CTkLabel(
            workspace, text="No columns available in the dataset.", font=("Arial", 15)
        ).pack(expand=True)
        return

    active_col = selected_col if selected_col in all_cols else all_cols[0]

    ctk.CTkLabel(
        workspace,
        text="Ranges & Outliers (Numeric IQR + Text One-Hot)",
        font=("Arial", 16, "bold"),
    ).pack(anchor="w", padx=15, pady=(10, 5))

    # 1. Overview table of all columns
    ranges_df = logic.get_all_ranges()
    top_table_frame = ctk.CTkFrame(workspace, height=150)
    top_table_frame.pack(fill="x", padx=15, pady=5)
    top_table_frame.pack_propagate(False)
    render_table(top_table_frame, ranges_df, max_rows=50)

    # 2. Column selector
    col_bar = ctk.CTkFrame(workspace)
    col_bar.pack(fill="x", padx=15, pady=5)
    ctk.CTkLabel(col_bar, text="Target Column:").pack(side="left", padx=10, pady=8)
    range_col_menu = ctk.CTkOptionMenu(
        col_bar,
        values=all_cols,
        command=lambda c: show_ranges_outliers_view(selected_col=c),
    )
    range_col_menu.set(active_col)
    range_col_menu.pack(side="left", padx=5, pady=8)

    # 3. Range controls
    range_bar = ctk.CTkFrame(workspace)
    range_bar.pack(fill="x", padx=15, pady=5)
    ctk.CTkLabel(range_bar, text="Range:").pack(side="left", padx=(10, 5), pady=8)

    min_entry = ctk.CTkEntry(range_bar, width=90, placeholder_text="Min (num/txt)")
    min_entry.pack(side="left", padx=4)

    max_entry = ctk.CTkEntry(range_bar, width=90, placeholder_text="Max (num/txt)")
    max_entry.pack(side="left", padx=4)

    range_mode = ctk.CTkOptionMenu(
        range_bar,
        values=[
            "Collapse: Clip to range",
            "Collapse: Drop outside range",
            "Expand/Shrink: Rescale (numeric)",
        ],
    )
    range_mode.pack(side="left", padx=8)

    ctk.CTkButton(
        range_bar, text="Apply Range", fg_color="green", command=apply_range
    ).pack(side="left", padx=8)

    # 4. Outliers controls and manual value entry
    out_diag = logic.get_outlier_diagnostics(active_col)
    out_bar = ctk.CTkFrame(workspace)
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

    outlier_action = ctk.CTkOptionMenu(out_bar, values=action_options)
    outlier_action.pack(side="left", padx=6)

    manual_outlier_entry = ctk.CTkEntry(
        out_bar, width=110, placeholder_text="Manual value"
    )
    manual_outlier_entry.pack(side="left", padx=6)

    ctk.CTkButton(
        out_bar,
        text="Apply Outlier Action",
        fg_color="#d35400",
        command=apply_outlier_action,
    ).pack(side="left", padx=6)

    ctk.CTkLabel(
        workspace, text=f"Outlier Rows Preview for '{active_col}' (up to 50):"
    ).pack(anchor="w", padx=15, pady=(5, 0))
    render_table(workspace, out_diag["outliers_preview"], max_rows=50)


def update_suggested_title(event=None):
    suggestion = logic.suggest_plot_title(
        chart_type_menu.get(),
        viz_x_menu.get(),
        viz_y_menu.get(),
    )
    viz_title_entry.delete(0, "end")
    viz_title_entry.insert(0, suggestion)


def render_chart():
    global current_fig, current_canvas

    try:
        fig = logic.create_figure(
            chart_type=chart_type_menu.get(),
            x_col=viz_x_menu.get(),
            y_col=viz_y_menu.get(),
            title=viz_title_entry.get(),
        )
    except ValueError as e:
        show_popup(title="Cannot Create Chart", message=str(e))
        return

    # Cleanly remove previous canvas before embedding the new one
    if current_canvas is not None:
        current_canvas.get_tk_widget().destroy()

    current_fig = fig
    current_canvas = FigureCanvasTkAgg(fig, master=plot_container)
    current_canvas.draw()
    current_canvas.get_tk_widget().pack(fill="both", expand=True, padx=5, pady=5)


def export_chart():
    if current_fig is None:
        show_popup(
            title="No Chart", message="Please generate a chart first before exporting."
        )
        return

    safe_name = viz_title_entry.get().strip().replace(" ", "_") or "chart"
    file_path = filedialog.asksaveasfilename(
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
    if not file_path:
        return
    try:
        logic.export_figure(current_fig, file_path)
        show_popup(title="Export Successful", message=f"Chart saved to:\n{file_path}")
    except Exception as e:
        show_popup(title="Export Error", message=f"Could not export chart:\n{e}")


def show_visualizations_view():
    global current_fig, current_canvas
    global chart_type_menu, viz_x_menu, viz_y_menu, viz_title_entry, plot_container

    if not require_data():
        return
    clear_workspace()
    current_fig = None
    current_canvas = None

    cols = list(logic.current_df.columns)
    if not cols:
        ctk.CTkLabel(
            workspace, text="No columns available to plot.", font=("Arial", 15)
        ).pack(expand=True)
        return

    y_options = ["None"] + cols

    ctk.CTkLabel(
        workspace, text="Data Visualizations", font=("Arial", 16, "bold")
    ).pack(anchor="w", padx=15, pady=(10, 5))

    # Row 1: Chart type and Column selectors
    ctrl_bar = ctk.CTkFrame(workspace)
    ctrl_bar.pack(fill="x", padx=15, pady=5)

    ctk.CTkLabel(ctrl_bar, text="Chart:").pack(side="left", padx=(10, 5), pady=8)
    chart_type_menu = ctk.CTkOptionMenu(
        ctrl_bar,
        values=["Histogram", "Scatter Plot", "Box Plot", "Bar Plot"],
        command=update_suggested_title,
    )
    chart_type_menu.pack(side="left", padx=5)

    ctk.CTkLabel(ctrl_bar, text="X Column:").pack(side="left", padx=(12, 5))
    viz_x_menu = ctk.CTkOptionMenu(
        ctrl_bar,
        values=cols,
        command=update_suggested_title,
    )
    viz_x_menu.pack(side="left", padx=5)

    ctk.CTkLabel(ctrl_bar, text="Y Column:").pack(side="left", padx=(12, 5))
    viz_y_menu = ctk.CTkOptionMenu(
        ctrl_bar,
        values=y_options,
        command=update_suggested_title,
    )
    viz_y_menu.set("None")
    viz_y_menu.pack(side="left", padx=5)

    # Row 2: Editable suggested title and action buttons
    title_bar = ctk.CTkFrame(workspace)
    title_bar.pack(fill="x", padx=15, pady=5)

    ctk.CTkLabel(title_bar, text="Chart Title:").pack(side="left", padx=(10, 5), pady=8)
    viz_title_entry = ctk.CTkEntry(title_bar, width=380)
    viz_title_entry.pack(side="left", padx=5, fill="x", expand=True)

    ctk.CTkButton(
        title_bar, text="Generate Chart", fg_color="green", command=render_chart
    ).pack(side="left", padx=(10, 5))

    ctk.CTkButton(
        title_bar, text="Export Chart", fg_color="#2980b9", command=export_chart
    ).pack(side="left", padx=(5, 10))

    # Plot area
    plot_container = ctk.CTkFrame(workspace)
    plot_container.pack(fill="both", expand=True, padx=15, pady=10)

    update_suggested_title()


def export_audit_log():
    if not require_data():
        return
    base_name, _ = os.path.splitext(logic.current_filename or "dataset")
    file_path = filedialog.asksaveasfilename(
        title="Export Audit Log Report",
        initialfile=f"audit_report_{base_name}.md",
        defaultextension=".md",
        filetypes=[
            ("Markdown Report (*.md)", "*.md"),
            ("Plain Text File (*.txt)", "*.txt"),
        ],
    )
    if not file_path:
        return
    try:
        logic.export_audit_log(file_path)
        show_popup(
            title="Export Successful", message=f"Audit log saved to:\n{file_path}"
        )
    except Exception as e:
        show_popup(title="Export Error", message=f"Could not export audit log:\n{e}")


def show_audit_view():
    if not require_data():
        return
    clear_workspace()

    header = ctk.CTkFrame(workspace, fg_color="transparent")
    header.pack(fill="x", padx=15, pady=(10, 5))

    ctk.CTkLabel(
        header, text="Audit Log (Change History)", font=("Arial", 16, "bold")
    ).pack(side="left")

    ctk.CTkButton(
        header,
        text="Export Report (.md / .txt)",
        fg_color="#2980b9",
        command=export_audit_log,
    ).pack(side="right")

    textbox = ctk.CTkTextbox(workspace)
    textbox.pack(fill="both", expand=True, padx=15, pady=10)

    log_lines = []
    for i, log in enumerate(logic.audit_log, 1):
        log_lines.append(f"{i}. {log}")
    textbox.insert("1.0", "\n".join(log_lines))
    textbox.configure(state="disabled")


# Sidebar widgets
title_label = ctk.CTkLabel(sidebar, text="Data Studio", font=("Arial", 20, "bold"))
title_label.pack(pady=(20, 15), padx=15)

load_button = ctk.CTkButton(sidebar, text="Load CSV", command=load_csv)
load_button.pack(pady=5, padx=15, fill="x")

export_csv_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
export_csv_frame.pack(pady=5, padx=15, fill="x")

csv_sep_selector = ctk.CTkSegmentedButton(
    export_csv_frame, values=[",", ";"], width=70
)
csv_sep_selector.set(",")
csv_sep_selector.pack(side="left", padx=(0, 5))

export_csv_button = ctk.CTkButton(
    export_csv_frame, text="Export CSV", fg_color="#2980b9", command=export_csv
)
export_csv_button.pack(side="left", fill="x", expand=True)

reset_button = ctk.CTkButton(
    sidebar, text="Reset to Raw", fg_color="#7f8c8d", command=reset_data
)
reset_button.pack(pady=5, padx=15, fill="x")

nav_heading = ctk.CTkLabel(
    sidebar, text="Inspect & Clean", font=("Arial", 13, "bold")
)
nav_heading.pack(pady=(20, 5), padx=15, anchor="w")

nav_buttons = [
    ("Dataset Preview", show_preview_view),
    ("Missing Data", show_missing_view),
    ("Duplicates", show_duplicates_view),
    ("Ranges & Outliers", show_ranges_outliers_view),
    ("Visualizations", show_visualizations_view),
    ("Audit Log", show_audit_view),
]
for label, cmd in nav_buttons:
    ctk.CTkButton(sidebar, text=label, anchor="w", command=cmd).pack(
        pady=4, padx=15, fill="x"
    )

# Status bar and initial workspace message
status_label = ctk.CTkLabel(status_bar, text="No dataset loaded.")
status_label.pack(side="left", padx=15, pady=8)

welcome_label = ctk.CTkLabel(
    workspace, text="Load a CSV file to begin.", font=("Arial", 16)
)
welcome_label.pack(expand=True)


if __name__ == "__main__":
    app.mainloop()