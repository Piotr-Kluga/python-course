import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
from PIL import Image
import shutil
import pandas as pd
from fpdf import FPDF
from docx import Document
from odf.text import P, H
from odf.opendocument import OpenDocumentText
from odf.opendocument import load as load_odt
from odf.teletype import extractText
from odf.namespaces import TEXTNS
from pathlib import Path
import re


app = ctk.CTk()
app.geometry("600x600")
app.minsize(600, 500)   
app.title("File Converter")

original_file_path = None
project_path = str(Path().resolve())+'\\project1'
converted_file_path = project_path + '\\converted'

main_frame = ctk.CTkFrame(app)
main_frame.pack(fill="both", expand=True, padx=10, pady=10)

button_container = ctk.CTkScrollableFrame(app)
button_container.pack(pady=20, padx=20, fill="both", expand=True)

TEXT_BLOCK_QNAMES = {
    (TEXTNS, "p"),  # Paragraph
    (TEXTNS, "h"),  # Heading
}


def verify_creation_of_file(ext):
    try:
        open(converted_file_path+'\\converted_file'+ext,mode='r',newline='',encoding='utf-8')
    except:
        show_popup('Failure!')
    else:
        show_popup('Success!')


def show_popup(message):
    # Create a new top-level window
    popup = ctk.CTkToplevel(app)
    popup.geometry("300x150")
    popup.title("Notification")

    # Keep popup focused on top of the main window
    popup.attributes("-topmost", True)
    popup.grab_set()

    # Message label
    label = ctk.CTkLabel(popup, text=message, font=("Arial", 14))
    label.pack(pady=20)


def clear_dynamic_buttons():
    """Remove existing buttons before rendering new ones."""
    for widget in button_container.winfo_children():
        widget.destroy()


def create_buttons_for_extension(ext):
    clear_dynamic_buttons()

    # Define specific buttons and actions per file format
    if ext == ".txt":
        ctk.CTkButton(button_container, text="To Docx", command=convert_txt_to_docx).pack(pady=6)
        ctk.CTkButton(button_container, text="To Odt", command=convert_txt_to_odt).pack(pady=6)
        ctk.CTkButton(button_container, text="To Pdf", command=convert_txt_to_pdf).pack(pady=6)

    elif ext == ".csv":
        ctk.CTkButton(button_container, text="To Json", command=convert_csv_to_json).pack(pady=6)

    elif ext == ".json":
        ctk.CTkButton(button_container, text="To Csv", command=convert_json_to_csv).pack(pady=6)

    elif ext == ".docx":
        ctk.CTkButton(button_container, text="To Txt", command=convert_docx_to_txt).pack(pady=6)
        ctk.CTkButton(button_container, text="To Pdf", command=convert_docx_to_pdf).pack(pady=6)

    elif ext == ".odt":
        ctk.CTkButton(button_container, text="To Txt", command=convert_odt_to_txt).pack(pady=6)

    else:
        ctk.CTkLabel(button_container, text=f"No specific tools for {ext} files.").pack(pady=10)


def load_file():
    global original_file_path
    file_path = filedialog.askopenfilename(
        filetypes=[("Supported Files", "*.csv *.json *.txt *.docx *.pdf *.odt")]
    )
    if not file_path:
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
    converted_file_path = destination
    return


def convert_csv_to_json():
    df = pd.read_csv(original_file_path)
    df.to_json(converted_file_path+'\\converted_file.json', orient='records', lines=True)
    verify_creation_of_file('.json')


def convert_json_to_csv():
    df = pd.read_json(original_file_path)
    df.to_csv(converted_file_path+'\\converted_file.csv', encoding='utf-8', index=False)
    verify_creation_of_file('.csv')


def convert_txt_to_docx():
    docx = Document()
    
    with open(original_file_path, mode='r',newline='',encoding='utf-8') as original_file:
        for x in original_file:
            text = x.rstrip("\r\n")
            docx.add_paragraph(text)
    
    docx.save(converted_file_path+'\\converted_file.docx')
    verify_creation_of_file('.docx')


def convert_txt_to_odt():
    odt = OpenDocumentText()
    
    with open(original_file_path, mode='r',newline='',encoding='utf-8') as original_file:
        for x in original_file:
            text = x.rstrip("\r\n")
            p=P(text=text)
            odt.text.addElement(p)
    
    odt.save(converted_file_path+'\\converted_file.odt')
    verify_creation_of_file('.odt')


def convert_txt_to_pdf():
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=15)
    with open(original_file_path, mode='r',newline='',encoding='utf-8') as original_file:
        for x in original_file:
            pdf.cell(200, 10, txt=x, ln=1, align='C')
        pdf.output(converted_file_path+'\\converted_file.pdf')
    verify_creation_of_file('.pdf')


def convert_docx_to_txt():
    docx = Document(original_file_path)
    lines = []
    for p in docx.paragraphs:
        lines.append(p.text)
    with open(converted_file_path+'\\converted_file.txt', "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    verify_creation_of_file('.txt')


def iter_text_blocks(node):
    for child in getattr(node, "childNodes", []):
        if getattr(child, "qname", None) and child.qname in TEXT_BLOCK_QNAMES:
            yield child
        else:
            yield from iter_text_blocks(child)


def convert_odt_to_txt():
    odt = load_odt(original_file_path)
    lines = []

    # In ODF XML, paragraphs and headings are represented by P and H elements.
    # We iterate child nodes or use getElementsByType to capture textual blocks:
    for element in iter_text_blocks(odt.body):
        lines.append(extractText(element))
    with open(converted_file_path+'\\converted_file.txt', "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    verify_creation_of_file('.txt')


def convert_docx_to_pdf():
    return


def convert_docx_to_odt():
    return


def convert_odt_to_pdf():
    return


def convert_odt_to_docx():
    return




title_label = ctk.CTkLabel(main_frame, text="File Converter", font=("Arial", 20, "bold"))
title_label.pack(pady=10)

load_button = ctk.CTkButton(main_frame, text="Load File to Convert", command=load_file)
load_button.pack(pady=5)

destination_button = ctk.CTkButton(main_frame, text="Choose destination", command=choose_destination)
destination_button.pack(pady=5)


if __name__ == "__main__":
    app.mainloop()