# Data Quality & Visualization Studio (Studio jakości i wizualizacji danych)

## 1. Overview and Purpose

**Data Quality & Visualization Studio** is a desktop application built with Python 3, **CustomTkinter**, **Pandas**, **Matplotlib**, and **Seaborn**. Its primary purpose is to guide users through a transparent, end-to-end data analysis workflow: loading a CSV dataset, inspecting its quality profile, diagnosing and cleaning anomalies, visualizing distributions and relationships, and exporting the cleaned data, charts, and a complete audit report.

Rather than silently modifying files, the application maintains an untouched copy of the raw dataset alongside the working dataset, displays real-time before/after metrics, and records every transformation in an exportable **Audit Log**.

## 2. Supported Features Matrix & Known Limitations

The application covers all required data profiling, cleaning, visualization, and export workflows across 6 interactive workspace views.

| Module | Supported Operations | Libraries Used | Description & Known Limitations |
| ----- | ----- | ----- | ----- |
| **CSV Loading & Preview** | Auto-detected CSV import (`,` / `;`), Raw vs. Current toggle, Column Profile, Descriptive Statistics | `pandas`, `tkinter.ttk` | Auto-detects separators using Pandas' Python engine and falls back to `latin1` on `UnicodeDecodeError`. **Limitation:** Preview tables display the first 100 rows (200 columns in profile) to keep the GUI responsive. |
| **Missing Data** | 7 cleanup strategies: drop fully empty rows/cols, drop any-missing rows, fill numeric with Mean / `0` / Min / Max (and text with `'unknown'`) | `pandas` | Reports fully vs. partially empty rows and columns with percentages before applying changes. **Limitation:** Preview shows up to 50 affected rows; all fill strategies impute missing text cells with `'unknown'`. |
| **Duplicates** | Detect & drop exact duplicate rows and exact duplicate columns | `pandas` | Sorts duplicated rows together so identical records can be inspected side-by-side before removal. **Limitation:** Only detects exact full-row or full-column duplicates (subset-key deduplication is not implemented). |
| **Range Rules** | Numeric & alphabetical `Clip` (clamp), `Drop` outside range, and Numeric `Rescale` (min-max normalization) | `pandas` | Allows constraining or rescaling column ranges on demand. **Limitation:** `Rescale` only supports non-constant numeric columns; text range comparisons are lexicographical (alphabetical, case-sensitive). |
| **Outlier Detection & Handling** | Numeric IQR ($1.5\times$), Text One-Hot Rare Categories ($< 5\%$), plus user-chosen actions (delete, cap to inlier max, $+5\%$, mean, mode, manual) | `pandas` | Detects anomalies without modifying them automatically. **Limitation:** IQR multiplier ($1.5$) and text rarity threshold ($5\%$) are fixed in the GUI; unique-ID text columns (where max category count $\le 1$) are automatically skipped. |
| **Visualizations** | Histogram (with KDE), Scatter Plot (with Pearson $r$), Box Plot (single or grouped), Bar Plot (counts or category means) | `matplotlib`, `seaborn` | Embeds figures directly inside the GUI with editable auto-suggested titles and axis labels. **Limitation:** Bar Plots display at most the top 20 categories; charts requiring numeric/non-constant data are blocked on invalid columns. |
| **Exports & Audit Log** | Export cleaned CSV (`,` or `;`), charts (`.png`, `.pdf`, `.svg`, `.jpg`), and Audit Reports (`.md`, `.txt`) | `pandas`, `matplotlib` | Saves high-resolution (300 DPI) figures and UTF-8 CSV/report files with timestamps and before/after comparisons. **Limitation:** Audit log is kept in session memory and resets when a new file is loaded. |

### Data Quality Rules & Analytical Principles

* **Encoding & CSV Separators:**

  * *Loading:* Uses `pd.read_csv(..., sep=None, engine="python")` to automatically recognize standard delimiters such as comma (`,`) and semicolon (`;`). If a file is not UTF-8 encoded, the loader safely falls back to `latin1`.

  * *Exporting:* Users explicitly select `,` or `;` via the sidebar selector; all exported CSV files and audit reports strictly use `UTF-8` encoding to preserve Polish diacritics and special characters.

* **Outlier Detection & Non-Automatic Handling:**

  * *Numeric Columns:* Outliers are flagged using the Interquartile Range (IQR) rule, identifying values below $Q_1 - 1.5 \cdot \text{IQR}$ or above $Q_3 + 1.5 \cdot \text{IQR}$. Columns with zero IQR (or constant values) return no outliers.

  * *Text Columns:* Categorical values are evaluated via one-hot encoding (`pd.get_dummies`). Any category accounting for less than $5\%$ of non-null rows is flagged as a rare outlier, except in unique-identifier columns where every category appears at most once.

  * *Analytical Justification:* Outliers are **never** removed automatically. Because an extreme observation may represent either a data-entry error or a legitimate rare event, the application previews all flagged rows and lets the user decide whether to leave them untouched, delete them, cap/replace them with statistical values (inlier max, $+5\%$ over inlier max, mean, mode), or enter a manual value.

* **Correlation Interpretation:**

  * Scatter Plots automatically compute and display the **Pearson correlation coefficient ($r$)** in the chart title. Correlation measures linear association between two numeric variables only and must not be interpreted as causation.

## 3. Project Structure, Installation, and Execution

### Project Structure

```text
.
├── main.py                 # Entry point with startup dependency verification
├── ui.py                   # CustomTkinter GUI, ttk.Treeview tables, and embedded Matplotlib canvas
├── logic.py                # Core data session, profiling, cleaning, visualization, and export logic
├── requirements.txt        # Third-party Python dependencies
├── test/
│   ├── test_logic.py       # Unit & integration tests for profiling, cleaning, charts, and exports
│   ├── test_ui.py          # GUI workflow, widget refresh, modal validation, and canvas tests
│   └── test_main.py        # Startup dependency check and application entrypoint tests
└── README.md               # Project documentation
```

### Running from Source Code

1. Ensure you have **Python 3.10+** installed (with standard `tkinter` support included).

2. Clone or download the repository containing `main.py`, `ui.py`, `logic.py`, and `requirements.txt`.

3. Install the required third-party Python dependencies:

   ```bash
   pip install -r requirements.txt
   ```

   *(Alternatively: `pip install customtkinter pandas matplotlib seaborn`)*

4. Launch the application:

   ```bash
   python main.py
   ```

## 4. Application Architecture, GUI Flow & Validation

The application separates business logic (`logic.py`) from the graphical interface (`ui.py`) and entry-point checks (`main.py`), fulfilling all architecture and validation requirements:

* **Startup Dependency Verification:** Before importing third-party modules, `main.py` checks for `customtkinter`, `pandas`, `matplotlib`, and `seaborn` via `importlib.util.find_spec`. If any package is missing, a native Tkinter error dialog displays the exact `pip install` command required and exits cleanly.

* **Non-Destructive Session & Reset to Raw:** Upon loading a CSV, `logic.py` preserves an immutable copy (`raw_df`) alongside the working dataset (`current_df`). Users can inspect raw vs. current data at any time and click **Reset to Raw** to restore the original dataset without restarting the application.

* **Controlled File & State Validation:**

  * Verifies file read permissions (`os.access(..., os.R_OK)`) before loading and rejects empty CSV files with a clear error popup.

  * Blocks navigation to analysis views via `require_data()` until a dataset is loaded.

  * Wraps file loading, cleaning operations, chart rendering, and file exports in `try/except` blocks so invalid inputs or write errors trigger user-friendly modal popups instead of crashing the app.

* **Dynamic Controls & Chart Validation:**

  * Column dropdowns, status bar counters, and diagnostic tables refresh dynamically after every load, cleaning action, or reset.

  * Plotting functions validate column types and variance—blocking invalid combinations (such as Histograms on text columns, Scatter Plots without two numeric columns, or charts on constant columns) with descriptive messages.

  * Previous `FigureCanvasTkAgg` widgets are explicitly destroyed before rendering a new chart to prevent overlapping plots or memory leaks.

## 5. Test Report (Raport testów)

The project includes an automated `pytest` test suite inside the `test/` directory (`test_logic.py`, `test_ui.py`, and `test_main.py`), using small, controlled DataFrames and temporary files (`tmp_path`) to verify both core data processing and live Tkinter/CustomTkinter GUI workflows.

### Running the Automated Test Suite

Install `pytest` if not already installed, then run the suite from the project root:

```bash
pip install pytest
pytest -v
```

*(Note: `test_ui.py` runs against a hidden Tkinter root window (`ui.app.withdraw()`) and automatically skips if executed in a headless environment without a display server.)*

### Minimal Test Matrix (Required Scenarios)

| Test Case | Expected Result | Automated Test & Evidence | Actual Outcome |
| ----- | ----- | ----- | ----- |
| **CSV with comma & semicolon separators** | Both files load into the exact expected row and column counts. | `test_logic.py::test_from_csv_comma_and_semicolon`<br>`test_ui.py::test_load_csv_error_does_not_crash_and_controls_refresh` | **Passed.** Auto-detection parses both `,` and `;` CSVs into `(2, 3)` frames and refreshes GUI column selectors dynamically. |
| **Numeric & text missing values** | Selected strategy cleans values and reports the exact count of changes before/after. | `test_logic.py::test_missing_data_diagnostics_and_cleanup`<br>`test_ui.py::test_missing_data_duplicates_and_reset_via_ui` | **Passed.** Verified empty row/col drops and `fill_mean`, `fill_const`, `fill_min`, `fill_max` (text imputed as `'unknown'`), with accurate before/after summaries and status bar updates. |
| **Duplicates** | Only exact full-row (or full-column) duplicates are removed; partial matches remain intact. | `test_logic.py::test_duplicates_detection_pairing_and_removal`<br>`test_ui.py::test_missing_data_duplicates_and_reset_via_ui` | **Passed.** Controlled duplicate rows are paired adjacent in preview; partial duplicate (`score=99`) is preserved while exact duplicate rows and duplicate columns (`score_copy`) are cleanly removed. |
| **Out-of-range values & outliers** | Diagnostics detect anomalies without mutating data until the user applies a rule. | `test_logic.py::test_outlier_and_range_detection_does_not_mutate_data`<br>`test_logic.py::test_apply_range_rules`<br>`test_ui.py::test_ranges_and_outliers_ui_validation_and_actions` | **Passed.** `get_all_ranges()` and `get_outlier_diagnostics()` leave `current_df` identical to `raw_df`; explicit `clip`, `drop`, and `rescale` rules apply only upon user action and reject invalid bounds (`min >= max`). |
| **Constant or non-numeric column in charts** | Invalid chart request is blocked with an informative message; no broken canvas is rendered. | `test_logic.py::test_visualizations_blocked_for_constant_or_non_numeric`<br>`test_ui.py::test_visualizations_blocking_and_canvas_replacement` | **Passed.** Raises `ValueError` in logic and triggers `"Cannot Create Chart"` popup in GUI for non-numeric Histograms/Bar averages, missing Scatter Y-axis, and constant columns. |
| **Export & reload verification** | Exported CSV reloads identically; PNG, PDF, and SVG chart files are valid and openable. | `test_logic.py::test_export_csv_and_reload`<br>`test_logic.py::test_export_figure_png_pdf_svg`<br>`test_ui.py::test_ui_exports_csv_chart_and_audit_log` | **Passed.** Both `,` and `;` exported CSVs reload equal to source DataFrame; binary headers/markup verified for PNG (`\x89PNG`), PDF (`%PDF`), and SVG (`<svg`). |

### Expanded Verification Matrix (Additional Automated Coverage)

| Test Area | Scenarios Verified | Automated Test Reference | Actual Outcome |
| ----- | ----- | ----- | ----- |
| **Encoding fallback & empty files** | `latin1` CSV (`café`) loads without crashing; empty header-only CSV raises `ValueError` and triggers `"Load Error"` popup; cancelling file dialog is a safe no-op. | `test_logic.py::test_from_csv_latin1_and_empty_error`<br>`test_ui.py::test_load_csv_error_does_not_crash_and_controls_refresh` | **Passed.** Graceful encoding fallback and non-crashing error dialogs verified. |
| **Column profile & descriptive stats** | Non-null count, missing count/percentage, unique values, and summary statistics (`mean`, etc.) are computed accurately. | `test_logic.py::test_profile_summary_and_descriptive_stats` | **Passed.** All 6 required profile metrics match expected values. |
| **Session Reset to Raw** | Resetting restores `current_df` to `raw_df` after destructive edits and appends an entry to the audit log. | `test_logic.py::test_reset_restores_raw_data`<br>`test_ui.py::test_missing_data_duplicates_and_reset_via_ui` | **Passed.** Restores original row/column counts and updates the GUI status bar. |
| **Outlier handling strategies (numeric & text)** | Numeric IQR actions (`to_max`, `over_max`, `to_mean`, `manual`, `delete`) and text one-hot rare-category actions (`to_mode`, `manual`) plus blank manual-input rejection. | `test_logic.py::test_handle_outliers`<br>`test_ui.py::test_ranges_and_outliers_ui_validation_and_actions` | **Passed.** All replacement strategies compute exact values and reject blank manual entries. |
| **Valid charts, Pearson $r$ & canvas cleanup** | Generates valid `Figure` objects for all 4 chart types, formats Pearson $r$ in Scatter Plot titles, and destroys previous `FigureCanvasTkAgg` widgets on redraw. | `test_logic.py::test_visualizations_valid_charts_and_titles`<br>`test_ui.py::test_visualizations_blocking_and_canvas_replacement` | **Passed.** All 4 chart types render cleanly with zero leaked Tk canvas widgets. |
| **Audit log export & export error guards** | Exports structured `.md` and `.txt` audit reports with before/after tables; rejects unsupported extensions (`.json`, `.bmp`, `\|` sep), ungenerated chart exports, and unwritable paths. | `test_logic.py::test_export_audit_log_md_and_txt`<br>`test_ui.py::test_ui_exports_csv_chart_and_audit_log` | **Passed.** Report content verified; write failures display `"Export Error"` without crashing. |
| **Startup dependency check & no-data guards** | `main.py` detects missing packages and exits with code `1` after showing a Tkinter alert; GUI blocks views/exports via `"No Data"` popup before a CSV is loaded. | `test_main.py::test_check_dependencies_all_present`<br>`test_main.py::test_check_dependencies_missing_exits`<br>`test_main.py::test_main_runs_ui_mainloop`<br>`test_ui.py::test_initial_state_and_requires_data` | **Passed.** Startup checks and initial-state guards function as designed. |

## 6. Credits & Disclosures

* **Author:** Piotr Kluga

* **Libraries & Technical Sources Used:**

  * **Standard Library:** `tkinter` (`ttk`, `filedialog`, `messagebox`), `os`, `sys`, `importlib.util`, `datetime`, `unittest.mock`, `runpy`

  * **Third-Party Libraries:** `customtkinter` (modern GUI), `pandas` (data profiling & cleaning), `matplotlib` (figure creation, Tk embedding & export), `seaborn` (statistical plotting), `pytest` (automated testing)

  * **Official Documentation Referenced:**

    * [Pandas `read_csv` Documentation](https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html)

    * [Pandas User Guide](https://pandas.pydata.org/docs/user_guide/index.html)

    * [Matplotlib: Embedding in Tk (`FigureCanvasTkAgg`)](https://matplotlib.org/stable/gallery/user_interfaces/embedding_in_tk_sgskip.html)

    * [Seaborn Tutorial](https://seaborn.pydata.org/tutorial.html)

* **AI Usage Disclosure:** AI was used to generate this README file and as a big help in prototyping application and speeding up development. Final revisions of application were done by hand

* **Version Control:** A logical commit history is maintained within the Git repository to document systematic progress across project milestones.