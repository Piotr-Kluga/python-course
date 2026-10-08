import customtkinter as ctk
from tkinter import filedialog, messagebox
import os



app = ctk.CTk()
app.geometry("800x800")
app.minsize(600, 500)   
app.title("Steganography Encoder/Decoder")

main_frame = ctk.CTkScrollableFrame(app)
main_frame.pack(fill="both", expand=True, padx=10, pady=10)
