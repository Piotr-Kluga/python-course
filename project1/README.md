# Universal File Converter

## Overview
Universal File Converter is a desktop application built with Python 3 and Tkinter/ttk. It allows users to easily convert files between various formats. The application features a clean Graphical User Interface (GUI) where users can select an input file, choose a destination directory, and pick from dynamically filtered target formats based on the input file's extension.

## Supported Conversions Matrix

The application supports 6 conversion directions divided into 3 distinct groups, preserving UTF-8 encoding (including Polish characters).

| Group | Source Format | Target Format | Description & Known Limitations |
| :--- | :--- | :--- | :--- |
| **A (Structural)** | `.csv` | `.json` | Converts tabular data. Assumes comma-separated values. |
| **A (Structural)** | `.json` | `.csv` | Expects an array of flat JSON objects. |
| **B (Text/Docs)** | `.txt` | `.pdf` | Converts plain text to Word document. Retains basic paragraph structure. |
| **B (Text/Docs)** | `.txt` | `.docx` | Converts plain text to .docx document. Retains basic paragraph structure. |
| **B (Text/Docs)** | `.txt` | `.odt` | Converts plain text to .odt document. Retains basic paragraph structure. |
| **B (Text/Docs)** | `.docx` | `.txt` | Extracts raw text from .docx. Complex formatting, macros, and images are ignored. |
| **B (Text/Docs)** | `.odt` | `.txt` | Extracts raw text from .odt. Complex formatting, macros, and images are ignored. |
| **C (Office/PDF)** | `.docx` | `.pdf` | Converts .docx to PDF. |
| **C (Office/PDF)** | `.docx` | `.odt` | Converts .docx to .odt. |
| **C (Office/PDF)** | `.odt` | `.pdf` | Converts .odt to PDF. |
| **C (Office/PDF)** | `.odt` | `.docx` | Converts .odt to .docx. |

### Data Structure Details (JSON/CSV)
*   **Encoding:** All text, CSV, and JSON operations strictly enforce `UTF-8` encoding to ensure proper handling of Polish diacritics.
*   **CSV to JSON:** The first row of the CSV is treated as headers. The output JSON is an array of objects, where keys are the column headers.
*   **JSON to CSV:** The input JSON must be an array of flat objects. The keys of the first object are extracted to form the CSV header row. Missing keys in subsequent objects are treated as empty strings.

## Installation and Execution

You can run this application in two ways: using the pre-compiled executable or running it directly from the Python source code.

### Option 1: Running the Pre-compiled Executable (Easiest)
You do not need Python installed for this method.
1. Download the `bin` and `dict` folders from the repository.
2. Ensure both folders are kept in the same parent directory.
3. Open the `bin` folder and double-click the executable file (e.g., `converter.exe` / `main.exe`).

### Option 2: Running from Source Code
If you prefer to run or compile the code manually:
1. Ensure you have **Python 3.10+** installed.
2. Clone or download the repository.
3. Install the required Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *(Note: This installs necessary libraries such as `python-docx`)*
4. Run the main application file:
   ```bash
   python main.py
   ```

### System Dependencies
*   **LibreOffice:** To use the Group C conversions (to `.pdf`), you **must** have LibreOffice installed on your system and available in your system's PATH. The application utilizes LibreOffice in `--headless` mode to perform these conversions safely in the background.

## Application Features & Validation
*   **Dynamic Format Selection:** The GUI only displays target formats valid for the selected input file.
*   **File Conflict Management:** Prompts the user or safely renames the file if a file with the target name already exists in the output directory.
*   **Error Handling:** Provides clear, user-friendly error messages if a file is corrupted, LibreOffice is missing, or write permissions are denied.
*   **Decoupled Architecture:** The conversion logic is strictly separated from the Tkinter GUI using a Registry pattern, meaning the UI never freezes during heavy conversions.

## Testing
The repository includes a set of sample files for testing purposes. You can find them in the `test_data` directory to verify all supported conversion paths, including files with Polish characters and edge cases (like empty values).

## Credits & Disclosures
*   **Author:** Piotr Kluga
*   **Libraries Used:** `tkinter`, `pathlib`, `pandas`, `customtkinter`, `fpdf`, `python-docx`, `odf`, `reportlab`, `os`, `re`
*   **AI Usage Disclosure:** Gemini was used to assist in generating this README structure, and as a help to find alternative to using libreoffice for Group C conversions