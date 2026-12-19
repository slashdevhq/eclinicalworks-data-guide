"""Answer six questions about ads, visits and money from a folder of CSV files.

    python3 example/run.py                     use the made-up demo data
    python3 example/run.py --csv my_folder     use your own files, same names and columns

Runs offline. The data is loaded into memory only. Nothing is saved or sent.
"""
import argparse
import csv
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
TABLES = ["patients", "appointments", "charges", "payments", "leads", "ad_spend"]


class DataError(Exception):
    """A problem in the CSV files that the user can fix."""


def load(folder):
    """Read the six CSV files into an in-memory SQLite database."""
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    for table in TABLES:
        load_table(db, table, Path(folder) / f"{table}.csv")
    return db


def load_table(db, table, path):
    if not path.is_file():
        raise DataError(f"Missing file: {path}")
    columns = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
    insert = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    except UnicodeDecodeError:
        raise DataError(f"{path.name} is not UTF-8. Save it again as 'CSV UTF-8'.") from None
    reader = csv.DictReader(lines)
    missing = [c for c in columns if c not in (reader.fieldnames or [])]
    if missing:
        raise DataError(f"{path.name} is missing column(s): {', '.join(missing)}")
    for row in reader:
        values = [(row[c] or "").strip() or None for c in columns]  # blank means unknown
        try:
            db.execute(insert, values)
        except sqlite3.IntegrityError as error:
            hint = ""
            if "FOREIGN KEY" in str(error):
                hint = " (it points to an ID that is not in the other file)"
            raise DataError(f"{path.name} line {reader.line_num}: {error}{hint}") from None
    if reader.line_num < 2:
        raise DataError(f"{path.name} has no rows")


def run_query(db, path):
    """Return the question, the column names and the rows of one .sql file."""
    sql = path.read_text(encoding="utf-8")
    question = sql.splitlines()[0].lstrip("- ")
    cursor = db.execute(sql)
    return question, [c[0] for c in cursor.description], cursor.fetchall()


def cell(value, column=""):
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:,.1f}" if column.endswith(("_pct", "_days")) else f"{value:,.2f}"
    return f"{value:,}" if isinstance(value, int) else value


def format_table(columns, rows):
    lines = [columns] + [[cell(v, c) for v, c in zip(row, columns)] for row in rows]
    widths = [max(len(line[i]) for line in lines) for i in range(len(columns))]
    is_text = [any(isinstance(row[i], str) for row in rows) for i in range(len(columns))]
    lines.insert(1, ["-" * w for w in widths])
    return "\n".join(
        "  ".join(v.ljust(w) if left else v.rjust(w) for v, w, left in zip(line, widths, is_text)).rstrip()
        for line in lines)


def main():
    parser = argparse.ArgumentParser(description="Join practice data with ad spend and answer six questions.")
    parser.add_argument("--csv", metavar="FOLDER", default=HERE / "data",
                        help="folder with your own six CSV files (default: the made-up demo data)")
    folder = Path(parser.parse_args().csv)
    try:
        db = load(folder)
    except DataError as error:
        sys.exit(f"Could not load the data. {error}")
    if folder == HERE / "data":
        print("Demo data. Every patient and every number is made up.\n")
    for path in sorted((HERE / "queries").glob("*.sql")):
        question, columns, rows = run_query(db, path)
        print(f"{path.stem[:2]}. {question}\n\n{format_table(columns, rows)}\n\n    How it is counted: queries/{path.name}\n")


if __name__ == "__main__":
    main()
