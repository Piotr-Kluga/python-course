import tkinter as tk
from tkinter import messagebox
import sys
import importlib.util

REQUIRED_MODULES = [
    ("customtkinter", "customtkinter"),
    ("pandas", "pandas"),
    ("matplotlib", "matplotlib"),
    ("seaborn", "seaborn"),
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


# Run check BEFORE importing ui (which loads third-party libraries)
check_dependencies()


import ui


if __name__ == "__main__":
    ui.app.mainloop()