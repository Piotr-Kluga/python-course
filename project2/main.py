from logic import DataProcessor
from ui import DataCleanupApp


def main():
    processor = DataProcessor()
    app = DataCleanupApp(processor)
    app.mainloop()


if __name__ == "__main__":
    main()