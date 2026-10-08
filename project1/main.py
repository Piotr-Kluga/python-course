import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
from PIL import Image
import shutil



app = ctk.CTk()
app.geometry("600x600")
app.minsize(600, 500)   
app.title("File Converter")

main_frame = ctk.CTkScrollableFrame(app)
main_frame.pack(fill="both", expand=True, padx=10, pady=10)

def load_file():
    global original_file, original_file_path
    file_path = filedialog.askopenfilename(filetypes=[("Text Files", "*.csv *.json *.txt *.docx *.pdf *.odt")])
    if file_path:
        original_file_path = file_path 
        original_file = Image.open(file_path).convert("RGB")
        



title_label = ctk.CTkLabel(main_frame, text="File to Convert", font=("Arial", 20, "bold"))
title_label.pack(pady=10)

load_button = ctk.CTkButton(main_frame, text="Load File to Convert", command=load_file)
load_button.pack(pady=5)



if __name__ == "__main__":
    app.mainloop()