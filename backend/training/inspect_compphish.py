import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

FILE_PATH = BASE_DIR / "datasets" / "compphish_external.xlsx"

excel = pd.ExcelFile(FILE_PATH)

print("\n===== AVAILABLE SHEETS =====")
print(excel.sheet_names)

for sheet in excel.sheet_names:

    df = pd.read_excel(excel, sheet_name=sheet)

    print(f"\n===== SHEET: {sheet} =====")

    print("\n===== DATASET SHAPE =====")
    print(df.shape)

    print("\n===== COLUMN NAMES =====")
    print(df.columns.tolist())

    print("\n===== FIRST 5 ROWS =====")
    print(df.head().to_string(index=False))

    print("\n===== DATA TYPES =====")
    print(df.dtypes)

    print("\n===== MISSING VALUES =====")
    print(df.isnull().sum())

    print("\n===== DUPLICATE ROWS =====")
    print(df.duplicated().sum())

    print("\n===== POSSIBLE LABEL COLUMNS =====")

    for column in df.columns:

        if 1 <= df[column].nunique() <= 20:

            print(f"\nColumn: {column}")
            print(df[column].value_counts(dropna=False))

print("\nDataset inspection completed!")