import pandas as pd


class DataProcessor:
    def __init__(self):
        self.df: pd.DataFrame | None = None

    def load_csv(self, filepath: str) -> tuple[int, int]:
        self.df = pd.read_csv(filepath, sep=None, engine="python")
        return self.df.shape