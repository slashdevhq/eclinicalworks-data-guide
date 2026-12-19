"""Answer six questions about ads, visits and money from a folder of CSV files.

    python3 example/run.py                     use the made-up demo data
    python3 example/run.py --csv my_folder     use your own files, same names and columns

Runs offline. The data is loaded into memory only. Nothing is saved or sent.
"""
import argparse
import csv
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
TABLES = ["patients", "appointments", "charges", "payments", "leads", "ad_spend"]

# Every other date must be today or earlier. A cancelled visit may have been planned for a later day.
DATES = {"first_visit_date", "booked_on", "scheduled_for", "service_date", "paid_on", "created_on", "day"}
AMOUNTS = {"billed_amount", "allowed_amount", "amount", "cost"}
NOT_NEGATIVE = {"cost", "clicks", "billed_amount", "allowed_amount"}

# Printed under questions 1 and 3 when leads from a paid source have no campaign_id.
MISSING_CAMPAIGN = {
    "01": "They count under (no paid campaign), so the real cost per lead is lower\n    than shown, and the cost per kept visit may be too.",
    "03": "Their patients count under (no paid campaign), so the patient counts and values above may be wrong.",
}

# Rows that are fine alone but contradict another row. Each query returns the line number of the bad
# row (rowid is the line number in the CSV file). :today is today's date.
CHECKS = [
    ("appointments", "booked_on is after scheduled_for",
     "SELECT rowid FROM appointments WHERE booked_on > scheduled_for"),
    ("appointments", "a completed or no_show visit is dated after today",
     "SELECT rowid FROM appointments WHERE status IN ('completed', 'no_show') AND scheduled_for > :today"),
    ("appointments", "is_new_patient is 0, but patients.csv has no first visit on or before this day",
     """SELECT a.rowid FROM appointments a JOIN patients p USING (patient_id)
        WHERE a.is_new_patient = 0 AND (p.first_visit_date IS NULL OR a.scheduled_for < p.first_visit_date)"""),
    ("appointments", "is_new_patient is 1, but patients.csv says the first visit was already over",
     """SELECT a.rowid FROM appointments a JOIN patients p USING (patient_id)
        WHERE a.is_new_patient = 1 AND a.scheduled_for > p.first_visit_date
          AND (a.status = 'completed' OR a.booked_on > p.first_visit_date)"""),
    ("appointments", "this is the patient's first visit in patients.csv, but is_new_patient is 0",
     """SELECT a.rowid FROM appointments a JOIN patients p USING (patient_id)
        WHERE a.status = 'completed' AND a.scheduled_for = p.first_visit_date
        GROUP BY a.patient_id HAVING MAX(a.is_new_patient) = 0"""),
    ("patients", "first_visit_date is not the first completed visit marked is_new_patient = 1",
     """SELECT p.rowid FROM patients p JOIN new_patients n USING (patient_id)
        WHERE n.first_kept_on IS NOT p.first_visit_date"""),
    ("charges", "patient_id is not the patient on this visit in appointments.csv",
     """SELECT c.rowid FROM charges c JOIN appointments a USING (appointment_id)
        WHERE c.patient_id <> a.patient_id"""),
    ("ad_spend", "this campaign_id is already used by another source. Make each ID unique, "
                 "for example by adding the platform name, here and in leads.csv",
     """SELECT s.rowid FROM ad_spend s
        JOIN (SELECT campaign_id, source, MIN(rowid) FROM ad_spend GROUP BY campaign_id) f USING (campaign_id)
        WHERE s.source <> f.source"""),
    ("leads", "source is not the one ad_spend.csv has for this campaign_id",
     """SELECT l.rowid FROM leads l
        JOIN (SELECT DISTINCT campaign_id, source FROM ad_spend) s USING (campaign_id)
        WHERE l.source <> s.source"""),
]


class DataError(Exception):
    """A problem in the CSV files that the user can fix."""


def load(folder, today=None):
    """Read the six CSV files into an in-memory SQLite database. Stop on anything doubtful."""
    today = today or date.today().isoformat()
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    try:
        for table in TABLES:
            load_table(db, table, Path(folder) / f"{table}.csv", today)
        check_sources(db)
        check_rows_agree(db, today)
        check_campaign_ids(db)
    except DataError:
        db.close()
        raise
    return db


def check_rows_agree(db, today):
    for table, problem, sql in CHECKS:
        bad = sorted(row[0] for row in db.execute(sql, {"today": today} if ":today" in sql else {}))
        if bad:
            more = f" ({len(bad) - 1:,} more like this)" if len(bad) > 1 else ""
            raise DataError(f"{table}.csv line {bad[0]}: {problem}{more}")


def check_sources(db):
    """One ad source, one spelling. Otherwise a paid lead could pass for an unpaid one."""
    known = {}  # simplified source -> the spelling used first in ad_spend.csv
    for line, source in db.execute("SELECT rowid, source FROM ad_spend ORDER BY rowid"):
        first = known.setdefault(simplify_source(source), source)
        if source != first:
            raise DataError(f"ad_spend.csv line {line}: source '{source}' is also written '{first}'. "
                            "Use one spelling")
    for line, source in db.execute("SELECT rowid, source FROM leads ORDER BY rowid"):
        match = known.get(simplify_source(source), source)
        if source != match:
            raise DataError(f"leads.csv line {line}: source '{source}' is written '{match}' in ad_spend.csv. "
                            "Use one spelling")


def check_campaign_ids(db):
    """Every campaign in leads.csv needs a row in ad_spend.csv, or its cost per visit comes out wrong."""
    known = {}  # simplified ID -> the spelling used in ad_spend.csv
    for line, campaign in db.execute("SELECT rowid, campaign_id FROM ad_spend ORDER BY rowid"):
        first = known.setdefault(simplify(campaign), campaign)
        if campaign != first:
            raise DataError(f"ad_spend.csv line {line}: campaign_id '{campaign}' is also written '{first}'. "
                            "Use one spelling")
    for line, campaign in db.execute(
            "SELECT rowid, campaign_id FROM leads WHERE campaign_id IS NOT NULL ORDER BY rowid"):
        match = known.get(simplify(campaign))
        if match is None:
            raise DataError(f"leads.csv line {line}: campaign_id '{campaign}' is not in ad_spend.csv. If it had "
                            "no ad spend, such as email, add a row with cost 0 there, or leave the ID blank here")
        if campaign != match:
            raise DataError(f"leads.csv line {line}: campaign_id '{campaign}' is not in ad_spend.csv. "
                            f"Did you mean '{match}'?")


def simplify(text):
    """Ignore capitals and spaces, to find values that were meant to be the same."""
    return "".join(text.split()).casefold()


def simplify_source(source):
    """Looser than simplify: also ignore punctuation and a final "s", so "search-ad" matches "search_ads"."""
    letters = "".join(c for c in source.casefold() if c.isalnum())
    return letters.removesuffix("s") or source


def load_table(db, table, path, today):
    if not path.is_file():
        raise DataError(f"Missing file: {path}")
    columns = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
    insert = f"INSERT INTO {table} (rowid, {', '.join(columns)}) VALUES (?{', ?' * len(columns)})"
    try:
        text = path.read_text(encoding="utf-8-sig")  # also turns every kind of line ending into \n
    except UnicodeDecodeError:
        raise DataError(f"{path.name} is not UTF-8. Save it again as 'CSV UTF-8'.") from None
    lines = text.split("\n")
    header = split_line(lines[0], f"{path.name} line 1")
    missing = [c for c in columns if c not in header]
    if missing:
        raise DataError(f"{path.name} is missing column(s): {', '.join(missing)}")
    twice = [c for c in columns if header.count(c) > 1]
    if twice:
        raise DataError(f"{path.name} has more than one column called: {', '.join(twice)}")
    positions = [header.index(c) for c in columns]
    for number, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        where = f"{path.name} line {number}"
        fields = split_line(line, where)
        if len(fields) != len(header):
            raise DataError(f"{where}: {len(fields)} values, but the header has {len(header)} columns. "
                            "Look for a comma inside a value, such as 1,151.37, or a cut-off row")
        values = [fields[i].strip() or None for i in positions]  # blank means unknown
        for column, value in zip(columns, values):
            if value is not None:
                check_value(column, value, today, where)
        try:
            db.execute(insert, [number, *values])
        except sqlite3.IntegrityError as error:
            hint = ""
            if "FOREIGN KEY" in str(error):
                hint = " (it points to an ID that is not in the other file)"
            elif "UNIQUE" in str(error) and table == "ad_spend":
                raise DataError(f"{where}: a second row for the same campaign and day. If it is a copy, remove it. "
                                "If your export is split by ad group or device, add it up to one row per campaign per day") from None
            raise DataError(f"{where}: {error}{hint}") from None
    if not count_rows(db, table):
        raise DataError(f"{path.name} has no rows")


def split_line(line, where):
    """Split one line of CSV. Reading line by line means a stray quote can't swallow the rows below it."""
    try:
        return next(csv.reader([line], strict=True), [])
    except csv.Error as error:
        raise DataError(f"{where}: can't read this row ({error}). Look for a quote that is never closed, "
                        "or a line break inside a value") from None


def check_value(column, value, today, where):
    if column in DATES:
        try:
            good = date.fromisoformat(value).isoformat() == value
        except ValueError:
            good = False
        if not good:
            raise DataError(f"{where}: {column} must be a real date like 2025-03-31")
        if value > today and column != "scheduled_for":
            raise DataError(f"{where}: {column} is after today ({today})")
    elif column in AMOUNTS and not re.fullmatch(r"-?[0-9]{1,12}(\.[0-9]+)?", value):
        raise DataError(f"{where}: {column} must be a plain number like 1151.37")
    elif column == "clicks" and not re.fullmatch(r"-?[0-9]{1,12}", value):
        raise DataError(f"{where}: {column} must be a whole number")
    if column in NOT_NEGATIVE and value.startswith("-"):
        raise DataError(f"{where}: {column} can't be negative")


def count_rows(db, table):
    return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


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
    print("Rows loaded. Check these against your export:")
    for table in TABLES:
        print(f"  {table + '.csv':<17}{count_rows(db, table):>9,}")
    blank = db.execute("""SELECT COUNT(*) FROM leads
        WHERE campaign_id IS NULL AND source IN (SELECT source FROM ad_spend)""").fetchone()[0]
    if blank:
        print(f"\nWarning: {blank:,} lead(s) from a paid source have no campaign_id. They count under "
              "(no paid campaign),\nso the real campaigns look more expensive than they are.")
    data_end = db.execute("SELECT MAX(paid_on) FROM payments").fetchone()[0]
    print(f"\nThe data ends on {data_end}, the date of the last payment. Is that right? Question 3 depends on it.\n")
    for path in sorted((HERE / "queries").glob("*.sql")):
        question, columns, rows = run_query(db, path)
        print(f"{path.stem[:2]}. {question}\n\n{format_table(columns, rows)}\n")
        if blank and path.stem[:2] in MISSING_CAMPAIGN:
            print(f"    Warning: {blank:,} lead(s) from a paid source have no campaign_id.\n"
                  f"    {MISSING_CAMPAIGN[path.stem[:2]]}\n")
        print(f"    How it is counted: queries/{path.name}\n")
    db.close()


if __name__ == "__main__":
    main()
