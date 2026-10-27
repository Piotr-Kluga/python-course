import tkinter as tk
from tkinter import filedialog, messagebox
import sys
import importlib.util

REQUIRED_MODULES = [
    ("customtkinter", "customtkinter"),
    ("pandas", "pandas"),
    ("fpdf", "fpdf2"),
    ("docx", "python-docx"),
    ("odf", "odfpy"),
]


def check_dependencies():
    missing_packages = []

    for module_name, pip_name in REQUIRED_MODULES:
        # Check if the module spec can be found without loading/executing it
        if importlib.util.find_spec(module_name) is None:
            missing_packages.append(pip_name)

    if missing_packages:
        # Create a hidden root window just to host the messagebox
        root = tk.Tk()
        root.withdraw()

        pip_command = f"pip install {' '.join(missing_packages)}"
        message = (
            "The following required packages are missing:\n\n"
            + "\n".join(f"• {pkg}" for pkg in missing_packages)
            + f"\n\nPlease install them by running:\n{pip_command}"
        )

        messagebox.showerror("Missing Dependencies", message)
        root.destroy()
        sys.exit(1)


# Run check BEFORE importing any third-party libraries
check_dependencies()


import customtkinter as ctk
import os
import pandas as pd
from fpdf import FPDF
from docx import Document

from odf.text import P, H, Span
from odf.opendocument import OpenDocumentText
from odf.opendocument import load as load_odt
from odf.teletype import extractText
from odf.namespaces import TEXTNS, TABLENS, STYLENS, FONS
from odf.table import Table, TableRow, TableCell
from odf.style import Style, TextProperties

from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table as RLTable,
    TableStyle,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

from pathlib import Path
import re

app = ctk.CTk()
app.geometry("600x600")
app.minsize(600, 500)
app.title("File Converter")

original_file_path = None
project_path = str(Path().resolve()) + "\\project1"
converted_file_path = project_path + "\\converted"
DEFAULT_FILENAME = 'converted_file'
converted_file_name = DEFAULT_FILENAME

main_frame = ctk.CTkFrame(app)
main_frame.pack(fill="both", expand=True, padx=10, pady=10)

button_container = ctk.CTkScrollableFrame(app)
button_container.pack(pady=20, padx=20, fill="both", expand=True)

TEXT_BLOCK_QNAMES = {
    (TEXTNS, "p"),  # Paragraph
    (TEXTNS, "h"),  # Heading
}
TABLE_QNAME = (TABLENS, "table")


def build_style_map(odt_doc):
    """Maps style names to their bold/italic boolean properties."""
    style_map = {}

    # Collect styles from both styles.xml and content.xml automatic styles
    all_styles = []
    if hasattr(odt_doc, "styles") and odt_doc.styles:
        all_styles.extend(getattr(odt_doc.styles, "childNodes", []))
    if hasattr(odt_doc, "automaticstyles") and odt_doc.automaticstyles:
        all_styles.extend(getattr(odt_doc.automaticstyles, "childNodes", []))

    for style in all_styles:
        name = style.getAttribute("name")
        if not name:
            continue

        is_bold, is_italic = False, False
        for child in getattr(style, "childNodes", []):
            if getattr(child, "qname", None) == (STYLENS, "text-properties"):
                # odfpy stores attributes in a dict child.attributes keyed by (namespace, localname)
                # or exposes them via plain lowercase string to getAttribute()
                attrs = getattr(child, "attributes", {})

                # Check both tuple keys and normalized string attributes
                weight = (
                    attrs.get((FONS, "font-weight"))
                    or child.getAttribute("fontweight")
                    or ""
                ).lower()

                font_style = (
                    attrs.get((FONS, "font-style"))
                    or child.getAttribute("fontstyle")
                    or ""
                ).lower()

                if weight in ("bold", "700", "800", "900"):
                    is_bold = True
                if font_style in ("italic", "oblique"):
                    is_italic = True

        style_map[name] = {"bold": is_bold, "italic": is_italic}

    return style_map


def extract_runs(element, style_map):
    """Recursively yields (text, is_bold, is_italic) tokens for an ODF block."""
    runs = []
    for child in getattr(element, "childNodes", []):
        # Plain text XML node
        if child.nodeType == 3:  # TEXT_NODE
            if child.data:
                runs.append((child.data, False, False))
        # Styled span
        elif getattr(child, "qname", None) == (TEXTNS, "span"):
            span_style = child.getAttribute((TEXTNS, "style-name")) or ""
            info = style_map.get(span_style, {"bold": False, "italic": False})
            text = extractText(child)
            if text:
                runs.append((text, info["bold"], info["italic"]))
        else:
            # Fallback for nested elements
            text = extractText(child)
            if text:
                runs.append((text, False, False))
    return runs


def iter_blocks(root_node):
    """
    Recursively walks all branches (sections, lists, root body)
    yielding top-level blocks: ('p', elem), ('h', elem), or ('table', elem).
    """
    for child in getattr(root_node, "childNodes", []):
        qname = getattr(child, "qname", None)
        if not qname:
            continue

        if qname == (TEXTNS, "p"):
            yield ("p", child)
        elif qname == (TEXTNS, "h"):
            yield ("h", child)
        elif qname == (TABLENS, "table"):
            yield ("table", child)
        else:
            # Traverse nested containers (e.g. text:section, draw:text-box, list-item)
            yield from iter_blocks(child)


def on_filename_change(event=None):
    """Updates the global variable whenever the user types or leaves the entry."""
    global converted_file_name
    
    # Strip whitespace to prevent accidental spaces
    user_input = filename_entry.get().strip()
    
    # If the user left it empty, fall back to default
    if not user_input:
        converted_file_name = DEFAULT_FILENAME
    else:
        converted_file_name = user_input

    # Optional: Visual status check
    status_label.configure(text=f"Current filename: {converted_file_name}")


def does_file_already_exist(ext) -> bool:
    try:
        open(
                    converted_file_path + "\\" + converted_file_name + "" + ext,
                    mode="r",
                    newline="",
                    encoding="utf-8",
        )
    except:
        return True
    else:
        return show_popup(message="File with this name already exists. \nDo you want to overwrite?", show_cancel=True)


def verify_creation_of_file(ext):
    try:
        open(
            converted_file_path + "\\" + converted_file_name + "" + ext,
            mode="r",
            newline="",
            encoding="utf-8",
        )
    except:
        show_popup(message="Failure!")
    else:
        show_popup(message="Success!")


def show_popup(title="Notice", message="Message", show_cancel=False):
    """
    Shows a modal popup and blocks execution until resolved.

    Returns:
        bool: True if 'Yes'/'OK' clicked, False if 'No' or closed via 'X'.
    """
    popup = ctk.CTkToplevel(app)
    popup.title(title)
    popup.geometry("320x160")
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

    # Message label
    label = ctk.CTkLabel(popup, text=message, font=("Arial", 14), wraplength=280)
    label.pack(pady=(25, 20))

    # Button container
    btn_frame = ctk.CTkFrame(popup, fg_color="transparent")
    btn_frame.pack(pady=5)

    if show_cancel:
        # 2-button layout: Yes / No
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
        # 1-button layout: OK
        ok_btn = ctk.CTkButton(btn_frame, text="OK", width=90, command=on_confirm)
        ok_btn.pack()

    # Pauses the caller until popup is destroyed
    app.wait_window(popup)
    return result["value"]


def clear_dynamic_buttons():
    """Remove existing buttons before rendering new ones."""
    for widget in button_container.winfo_children():
        widget.destroy()


def create_buttons_for_extension(ext):
    clear_dynamic_buttons()

    # Define specific buttons and actions per file format
    if ext == ".txt":
        ctk.CTkButton(
            button_container, text="To Docx", command=convert_txt_to_docx
        ).pack(pady=6)
        ctk.CTkButton(button_container, text="To Odt", command=convert_txt_to_odt).pack(
            pady=6
        )
        ctk.CTkButton(button_container, text="To Pdf", command=convert_txt_to_pdf).pack(
            pady=6
        )

    elif ext == ".csv":
        ctk.CTkButton(
            button_container, text="To Json", command=convert_csv_to_json
        ).pack(pady=6)

    elif ext == ".json":
        ctk.CTkButton(
            button_container, text="To Csv", command=convert_json_to_csv
        ).pack(pady=6)

    elif ext == ".docx":
        ctk.CTkButton(
            button_container, text="To Txt", command=convert_docx_to_txt
        ).pack(pady=6)
        ctk.CTkButton(
            button_container, text="To Pdf", command=convert_docx_to_pdf
        ).pack(pady=6)
        ctk.CTkButton(
            button_container, text="To Odt", command=convert_docx_to_odt
        ).pack(pady=6)

    elif ext == ".odt":
        ctk.CTkButton(button_container, text="To Txt", command=convert_odt_to_txt).pack(
            pady=6
        )
        ctk.CTkButton(button_container, text="To Pdf", command=convert_odt_to_pdf).pack(
            pady=6
        )
        ctk.CTkButton(
            button_container, text="To Docx", command=convert_odt_to_docx
        ).pack(pady=6)

    else:
        ctk.CTkLabel(button_container, text=f"No specific tools for {ext} files.").pack(
            pady=10
        )


def load_file():
    global original_file_path
    file_path = filedialog.askopenfilename(
        filetypes=[("Supported Files", "*.csv *.json *.txt *.docx *.pdf *.odt")]
    )
    if not file_path:
        return
    if not os.access(file_path, os.R_OK):
        show_popup(message="Can't read this file")
        return
    original_file_path = file_path

    # Extract extension in lowercase (e.g., '.csv', '.pdf')
    _, ext = os.path.splitext(file_path)
    create_buttons_for_extension(ext.lower())


def choose_destination():
    global converted_file_path
    destination = filedialog.askdirectory()
    if not destination:
        return
    if not os.access(destination, os.W_OK):
        show_popup(message="Can't write in this directory")
        return
    converted_file_path = destination
    return


def convert_csv_to_json():
    if not does_file_already_exist(".json"):
            return
    df = pd.read_csv(original_file_path)
    df.to_json(
        converted_file_path + "\\" + converted_file_name + ".json", orient="records", lines=True
    )
    verify_creation_of_file(".json")


def convert_json_to_csv():
    if not does_file_already_exist(".csv"):
            return
    df = pd.read_json(original_file_path, orient="records", lines=True)
    df.to_csv(
        converted_file_path + "\\" + converted_file_name + ".csv", encoding="utf-8", index=False
    )
    verify_creation_of_file(".csv")


def convert_txt_to_docx():
    if not does_file_already_exist(".docx"):
            return
    docx = Document()

    with open(
        original_file_path, mode="r", newline="", encoding="utf-8"
    ) as original_file:
        for x in original_file:
            text = x.rstrip("\r\n")
            docx.add_paragraph(text)

    docx.save(converted_file_path + "\\" + converted_file_name + ".docx")
    verify_creation_of_file(".docx")


def convert_txt_to_odt():
    if not does_file_already_exist(".odt"):
            return
    odt = OpenDocumentText()

    with open(
        original_file_path, mode="r", newline="", encoding="utf-8"
    ) as original_file:
        for x in original_file:
            text = x.rstrip("\r\n")
            p = P(text=text)
            odt.text.addElement(p)

    odt.save(converted_file_path + "\\" + converted_file_name + ".odt")
    verify_creation_of_file(".odt")


def convert_txt_to_pdf():
    if not does_file_already_exist(".pdf"):
        return
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=15)
    with open(
        original_file_path, mode="r", newline="", encoding="utf-8"
    ) as original_file:
        for x in original_file:
            pdf.cell(200, 10, txt=x, ln=1, align="C")
        pdf.output(converted_file_path + "\\" + converted_file_name + ".pdf")
    verify_creation_of_file(".pdf")


def convert_docx_to_txt():
    if not does_file_already_exist(".txt"):
            return
    docx = Document(original_file_path)
    lines = []
    for p in docx.paragraphs:
        lines.append(p.text)
    with open(converted_file_path + "\\" + converted_file_name + ".txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    verify_creation_of_file(".txt")


def iter_text_blocks(node):
    for child in getattr(node, "childNodes", []):
        if getattr(child, "qname", None) and child.qname in TEXT_BLOCK_QNAMES:
            yield child
        else:
            yield from iter_text_blocks(child)


def convert_odt_to_txt():
    if not does_file_already_exist(".txt"):
            return
    odt = load_odt(original_file_path)
    lines = []

    # In ODF XML, paragraphs and headings are represented by P and H elements.
    # We iterate child nodes or use getElementsByType to capture textual blocks:
    for element in iter_text_blocks(odt.body):
        lines.append(extractText(element))
    with open(converted_file_path + "\\" + converted_file_name + ".txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    verify_creation_of_file(".txt")


def convert_docx_to_pdf():
    if not does_file_already_exist(".pdf"):
            return
    doc = Document(original_file_path)
    pdf = SimpleDocTemplate(
        converted_file_path + "\\" + converted_file_name + ".pdf", pagesize=letter
    )
    story = []

    styles = getSampleStyleSheet()
    normal_style = styles["Normal"]

    # 1. Transfer paragraphs (converting bold/italic runs into ReportLab mini-HTML)
    for p in doc.paragraphs:
        if not p.text.strip():
            story.append(Spacer(1, 10))
            continue

        xml_runs = []
        for r in p.runs:
            t = r.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            if r.bold:
                t = f"<b>{t}</b>"
            if r.italic:
                t = f"<i>{t}</i>"
            xml_runs.append(t)

        para_text = "".join(xml_runs)
        story.append(Paragraph(para_text, normal_style))
        story.append(Spacer(1, 6))

    # 2. Transfer tables
    for table in doc.tables:
        table_data = []
        for row in table.rows:
            row_data = [
                Paragraph(cell.text.replace("\n", "<br/>"), normal_style)
                for cell in row.cells
            ]
            table_data.append(row_data)

        if table_data:
            rl_table = RLTable(table_data)
            rl_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            story.append(rl_table)
            story.append(Spacer(1, 12))

    pdf.build(story)
    verify_creation_of_file(".pdf")


def convert_docx_to_odt():
    if not does_file_already_exist(".odt"):
            return
    doc = Document(original_file_path)
    odt_doc = OpenDocumentText()

    # Predefine styles for bold / italic runs
    bold_style = Style(name="BoldStyle", family="text")
    bold_style.addElement(
        TextProperties(
            fontweight="bold", fontweightasian="bold", fontweightcomplex="bold"
        )
    )
    odt_doc.styles.addElement(bold_style)

    italic_style = Style(name="ItalicStyle", family="text")
    italic_style.addElement(
        TextProperties(
            fontstyle="italic", fontstyleasian="italic", fontstylecomplex="italic"
        )
    )
    odt_doc.styles.addElement(italic_style)

    bold_italic_style = Style(name="BoldItalicStyle", family="text")
    bold_italic_style.addElement(TextProperties(fontweight="bold", fontstyle="italic"))
    odt_doc.styles.addElement(bold_italic_style)

    # 1. Transfer Paragraphs and formatted runs
    for paragraph in doc.paragraphs:
        p = P()
        for run in paragraph.runs:
            if not run.text:
                continue

            # Match run formatting to defined ODF styles
            if run.bold and run.italic:
                p.addElement(Span(stylename=bold_italic_style, text=run.text))
            elif run.bold:
                p.addElement(Span(stylename=bold_style, text=run.text))
            elif run.italic:
                p.addElement(Span(stylename=italic_style, text=run.text))
            else:
                p.addText(run.text)

        odt_doc.text.addElement(p)

    # 2. Transfer Tables
    for table in doc.tables:
        odt_table = Table()
        for row in table.rows:
            odt_row = TableRow()
            for cell in row.cells:
                odt_cell = TableCell()
                for p_cell in cell.paragraphs:
                    p = P(text=p_cell.text)
                    odt_cell.addElement(p)
                odt_row.addElement(odt_cell)
            odt_table.addElement(odt_row)
        odt_doc.text.addElement(odt_table)

    odt_doc.save(converted_file_path + "\\" + converted_file_name + ".odt")
    verify_creation_of_file(".odt")


def sanitize_reportlab_text(text: str) -> str:
    """Escapes XML entities so ReportLab's parser never breaks."""
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&apos;")
    # Remove ASCII control characters that invalidate PDF streams
    text = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", text)
    return text


def convert_odt_to_pdf():
    if not does_file_already_exist(".pdf"):
            return
    odt_doc = load_odt(original_file_path)
    style_map = build_style_map(odt_doc)

    pdf = SimpleDocTemplate(
        converted_file_path + "\\" + converted_file_name + ".pdf",
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54,
    )
    story = []

    styles = getSampleStyleSheet()
    normal_style = styles["Normal"]
    normal_style.leading = 14

    heading_style = styles["Heading1"]
    heading_style.leading = 20

    body_root = getattr(odt_doc, "text", None) or getattr(odt_doc, "body", None)

    for block_type, elem in iter_blocks(body_root):
        if block_type in ("p", "h"):
            runs = extract_runs(elem, style_map)
            formatted_chunks = []

            for text, bold, italic in runs:
                clean_text = sanitize_reportlab_text(text)
                if not clean_text:
                    continue
                if bold and italic:
                    clean_text = f"<b><i>{clean_text}</i></b>"
                elif bold:
                    clean_text = f"<b>{clean_text}</b>"
                elif italic:
                    clean_text = f"<i>{clean_text}</i>"
                formatted_chunks.append(clean_text)

            full_html = "".join(formatted_chunks).strip()
            if not full_html:
                story.append(Spacer(1, 8))
                continue

            target_style = heading_style if block_type == "h" else normal_style
            story.append(Paragraph(full_html, target_style))
            story.append(Spacer(1, 6))

        elif block_type == "table":
            table_data = []
            rows = [
                r
                for r in getattr(elem, "childNodes", [])
                if getattr(r, "qname", None) == (TABLENS, "table-row")
            ]
            for row in rows:
                cells = [
                    c
                    for c in getattr(row, "childNodes", [])
                    if getattr(c, "qname", None) == (TABLENS, "table-cell")
                ]
                row_data = [
                    Paragraph(
                        sanitize_reportlab_text(extractText(c).strip()).replace(
                            "\n", "<br/>"
                        ),
                        normal_style,
                    )
                    for c in cells
                ]
                if row_data:
                    table_data.append(row_data)

            if table_data:
                rl_table = RLTable(table_data)
                rl_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ]
                    )
                )
                story.append(rl_table)
                story.append(Spacer(1, 12))

    # If the document is completely empty, prevent ReportLab from writing an invalid 0-page PDF
    if not story:
        story.append(Paragraph(" ", normal_style))

    pdf.build(story)
    verify_creation_of_file(".pdf")


def convert_odt_to_docx():
    if not does_file_already_exist(".docx"):
            return
    odt_doc = load_odt(original_file_path)
    style_map = build_style_map(odt_doc)
    doc = Document()

    body_root = getattr(odt_doc, "text", None) or getattr(odt_doc, "body", None)

    for block_type, elem in iter_blocks(body_root):
        if block_type in ("p", "h"):
            p = doc.add_heading(level=1) if block_type == "h" else doc.add_paragraph()
            runs = extract_runs(elem, style_map)

            for text, bold, italic in runs:
                if text:
                    run = p.add_run(text)
                    run.bold = bold
                    run.italic = italic

        elif block_type == "table":
            rows = [
                r
                for r in getattr(elem, "childNodes", [])
                if getattr(r, "qname", None) == (TABLENS, "table-row")
            ]
            if not rows:
                continue

            first_cells = [
                c
                for c in getattr(rows[0], "childNodes", [])
                if getattr(c, "qname", None) == (TABLENS, "table-cell")
            ]
            col_count = len(first_cells) or 1
            table = doc.add_table(rows=len(rows), cols=col_count)
            table.style = "Table Grid"

            for r_idx, row in enumerate(rows):
                cells = [
                    c
                    for c in getattr(row, "childNodes", [])
                    if getattr(c, "qname", None) == (TABLENS, "table-cell")
                ]
                for c_idx, cell in enumerate(cells[:col_count]):
                    table.cell(r_idx, c_idx).text = extractText(cell).strip()

    doc.save(converted_file_path + "\\" + converted_file_name + ".docx")
    verify_creation_of_file(".docx")


title_label = ctk.CTkLabel(
    main_frame, text="File Converter", font=("Arial", 20, "bold")
)
title_label.pack(pady=10)

load_button = ctk.CTkButton(main_frame, text="Load File to Convert", command=load_file)
load_button.pack(pady=5)

destination_button = ctk.CTkButton(
    main_frame, text="Choose destination", command=choose_destination
)
destination_button.pack(pady=5)

label = ctk.CTkLabel(main_frame, text="Enter Output Filename:", font=("Arial", 14))
label.pack(pady=(30, 5))

# Text Entry with placeholder
filename_entry = ctk.CTkEntry(
    main_frame,
    placeholder_text=f"e.g. {DEFAULT_FILENAME}",
    width=260
)
filename_entry.pack(pady=5)

# Bind key release (<KeyRelease>) to update the global variable live as the user types
filename_entry.bind("<KeyRelease>", on_filename_change)

# Status label to demonstrate the global variable updating in real time
status_label = ctk.CTkLabel(main_frame, text=f"Current filename: {converted_file_name}", text_color="gray")
status_label.pack(pady=10)


if __name__ == "__main__":
    app.mainloop()
