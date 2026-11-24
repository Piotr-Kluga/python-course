import customtkinter as ctk
from tkinter import filedialog, messagebox
from logic import DataProcessor


class DataCleanupApp(ctk.CTk):
    def __init__(self, processor: DataProcessor):
        super().__init__()
        self.processor = processor

        self.title("Data Cleanup")
        self.geometry("400x200")

        ctk.CTkButton(self, text="Load CSV", command=self.load_file).pack(pady=30)
        self.status_label = ctk.CTkLabel(self, text="No file loaded.")
        self.status_label.pack(pady=10)

    def load_file(self):
        filepath = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not filepath:
            return
        try:
            rows, cols = self.processor.load_csv(filepath)
            self.status_label.configure(text=f"Loaded: {rows} rows, {cols} columns")
        except Exception as e:
            messagebox.showerror("Error", str(e))