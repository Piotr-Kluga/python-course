# Universal File Converter (Uniwersalny konwerter plików)

## 1. Overview and Purpose

Universal File Converter is a desktop application built with Python 3 and **CustomTkinter** (alongside standard `tkinter` dialogs). Its primary purpose is to allow users to easily convert files between various document and data formats through a modern Graphical User Interface (GUI). The application lets users select an input file, choose an output directory, customize the output filename in real time, and dynamically presents only the valid conversion options based on the selected file's extension.

## 2. Supported Conversions Matrix & Known Limitations

The application supports **11 conversion paths** across the 3 required functional groups.

| Group | Source Format | Target Format | Library Used | Description & Known Limitations | 
| ----- | ----- | ----- | ----- | ----- | 
| **A (Structural)** | `.csv` | `.json` | `pandas` | Converts tabular data. **Limitation:** Assumes comma-separated values. | 
| **A (Structural)** | `.json` | `.csv` | `pandas` | Converts JSON to CSV. **Limitation:** Expects an array of flat JSON objects. Nested JSON structures are not flattened automatically. | 
| **B (Text/Docs)** | `.txt` | `.pdf` | `fpdf2` | Converts plain text to PDF. Retains basic paragraph structure using Arial font. | 
| **B (Text/Docs)** | `.txt` | `.docx` | `python-docx` | Converts plain text lines into Word paragraphs. | 
| **B (Text/Docs)** | `.txt` | `.odt` | `odfpy` | Converts plain text lines into OpenDocument Text paragraphs. | 
| **B (Text/Docs)** | `.docx` | `.txt` | `python-docx` | Extracts paragraph text into a plain text file. **Limitation:** Complex formatting, macros, tables, and images are ignored. | 
| **B (Text/Docs)** | `.odt` | `.txt` | `odfpy` | Extracts text blocks into a plain text file. **Limitation:** Complex formatting, macros, tables, and images are ignored. | 
| **C (Office/PDF)** | `.docx` | `.pdf` | `python-docx`, `reportlab` | Transfers paragraphs (preserving **bold** and *italic*) and tables to PDF. **Limitation:** Does not preserve exact page layouts, margins, or embedded images. | 
| **C (Office/PDF)** | `.docx` | `.odt` | `python-docx`, `odfpy` | Transfers paragraphs (preserving **bold** and *italic*) and tables to `.odt`. **Limitation:** Advanced styles and nested tables may not render perfectly. | 
| **C (Office/PDF)** | `.odt` | `.pdf` | `odfpy`, `reportlab` | Parses ODF styles, headings, paragraphs (**bold**/*italic*), and tables into PDF. **Limitation:** Ignores page breaks and images. | 
| **C (Office/PDF)** | `.odt` | `.docx` | `odfpy`, `python-docx` | Parses ODF styles, headings, paragraphs (**bold**/*italic*), and tables into `.docx`. | 

### Data Structure Details (JSON/CSV) & Encoding

* **Encoding (Polish Characters):** All text, CSV, and JSON operations strictly enforce `UTF-8` encoding to ensure proper handling of Polish diacritics and special characters across all formats.

* **JSON / CSV Format:** Conversions utilize **JSON Lines (JSONL)** format (`orient="records"`, `lines=True`).

  * *CSV to JSON:* The first row of the CSV is parsed as headers. The output JSON is an array of objects where keys are the column headers.

  * *JSON to CSV:* The input JSON must be an array of flat objects. Keys from the objects form the CSV header row.

## 3. Installation and Execution

You can run this application in two ways: using a standalone pre-compiled executable or running it directly from the Python source code. **External software like LibreOffice or Microsoft Word is NOT required** for either method, as all document and PDF conversions are handled natively via Python libraries.

### Option 1: Running the Pre-compiled Executable (Easiest)
This project includes a standalone executable built with PyInstaller. You do not need to install Python or any external dependencies to use this method.

1. Download the compiled `.exe` file (e.g., `main.exe` or `converter.exe`) from the repository releases/binaries/distribution folder.
2. Double-click the `.exe` file to launch the application.
*(Note: Because the executable is not digitally signed, Windows SmartScreen or your antivirus might display a prompt. You can safely select "More info" and "Run anyway".)*

### Option 2: Running from Source Code (Pure-Python)
If you prefer to run or inspect the application from its source code:

1. Ensure you have **Python 3.10+** installed.
2. Clone or download the repository (ensure you have the `main.py` and `requirements.txt`).
3. Install the required third-party Python dependencies:

   ```bash
   pip install -r requirements.txt
   ```

   *(Alternatively: `pip install customtkinter pandas fpdf2 python-docx odfpy reportlab`)*

4. Run the main application file:

   ```bash
   python main.py
   ```

## 4. Application Features & Validation

The application fulfills all robust GUI and validation requirements:

* **Dynamic Format Selection (Unsupported Pairs):** Upon loading a file, the GUI inspects the extension and dynamically renders conversion buttons *only* for supported target formats. It is impossible to request an unsupported conversion.

* **File Conflict & Overwrite Protection:** Before converting, the app checks if the target file already exists in the output directory. If it does, a modal confirmation dialog prompts the user to confirm the overwrite or cancel.

* **Permission & State Verification:**

  * Checks read permissions (`os.R_OK`) when loading files.

  * Checks write permissions (`os.W_OK`) when selecting destination folders.

  * Uses `try/except` blocks during file writing to catch corruption or access errors, displaying a user-friendly `Success!` or `Failure!` modal popup without crashing.

* **Startup Dependency Verification:** Upon launch (if running from source), `main.py` automatically checks for required pip packages. If any are missing, a native UI popup displays the exact `pip install` command needed, fulfilling the missing-library handling requirement.

## 5. Test Report (Raport testów)

The repository includes a `test_data` directory. The application has been tested against the required minimal test matrix:

| Test Case | Expected Result | Actual Outcome | 
| ----- | ----- | ----- | 
| **Valid files in supported groups** | Generates an openable file with correct content. | **Passed.** All 11 paths produce valid files. | 
| **Invalid/Corrupted input file** | No app crash; explicit error message shown. | **Passed.** Handled via try-except during parsing, triggering a "Failure!" popup instead of crashing. | 
| **Unsupported conversion pair** | Option hidden/blocked; no conversion attempt. | **Passed.** GUI dynamically clears and only spawns buttons matching the input extension. | 
| **Missing library/dependency** | Controlled error with instructions on how to resolve. | **Passed.** `check_dependencies()` catches missing modules before the app fully loads and shows a UI alert with the pip command. | 
| **Target file already exists** | Prompt to overwrite or rename. | **Passed.** Handled by `does_file_already_exist()`, which triggers a Yes/No modal dialog before proceeding. | 
| **Polish characters & Empty vals** | Characters and structure remain intact. | **Passed.** Explicit `encoding="utf-8"` in all `open()` and `pandas` calls perfectly preserves diacritics. Empty CSV cells are safely parsed. | 

## 6. Credits & Disclosures

* **Author:** Piotr Kluga

* **Libraries & Sources Used:**

  * Standard Library: `tkinter`, `pathlib`, `os`, `sys`, `importlib`, `re`

  * Third-Party: `customtkinter` (GUI), `pandas` (CSV/JSON), `fpdf2` & `reportlab` (PDF generation), `python-docx` (Word processing), `odfpy` (OpenDocument processing).

* **AI Usage Disclosure:** Gemini was used to assist in generating this README structure, as a help to find pure-Python alternatives (such as `ReportLab`, `odfpy`, and `python-docx`) to replace LibreOffice for Group C conversions, and to help create additional complex helper functions to parse and format docx/odt XML structures (e.g., `iter_blocks`, `build_style_map`, `extract_runs`, and `iter_text_blocks`).

* **Version Control:** A logical commit history (Changelog) is maintained within the Git repository to demonstrate systematic progress across milestones.