"""Run with: python3 -m unittest discover -s example

The expected totals are worked out in plain Python, straight from the CSVs.
If a join in the SQL counted a row twice, the two would no longer agree.
test_by_hand.py checks every output column against answers worked out by hand.
"""
import csv
import re
import shutil
import tempfile
import unittest
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import make_data
import run


def read(table):
    with open(make_data.DATA / f"{table}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class ExampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.csv = {table: read(table) for table in run.TABLES}
        cls.db = run.load(make_data.DATA)
        cls.addClassCleanup(cls.db.close)
        cls.answers = {}
        for path in (run.HERE / "queries").glob("*.sql"):
            _, columns, rows = run.run_query(cls.db, path)
            cls.answers[path.stem[:2]] = [dict(zip(columns, row)) for row in rows]

        # Credit each new patient to a campaign, without using the SQL view.
        booked, cls.first_kept = {}, {}
        for a in cls.csv["appointments"]:
            if a["is_new_patient"] == "1":
                pid = a["patient_id"]
                booked[pid] = min(booked.get(pid, "9999"), a["booked_on"])
                if a["status"] == "completed":
                    cls.first_kept[pid] = min(cls.first_kept.get(pid, "9999"), a["scheduled_for"])
        names = {s["campaign_id"]: s["campaign_name"] for s in cls.csv["ad_spend"]}
        cls.campaign_of = dict.fromkeys(booked, "(no paid campaign)")
        for lead in sorted(cls.csv["leads"], key=lambda r: (r["created_on"], r["lead_id"]), reverse=True):
            pid = lead["patient_id"]
            if pid in booked and lead["created_on"] <= booked[pid]:
                cls.campaign_of[pid] = names.get(lead["campaign_id"], "(no paid campaign)")

    def total(self, answer, column):
        return sum(row[column] or 0 for row in self.answers[answer])

    def test_generator_is_repeatable(self):
        with tempfile.TemporaryDirectory() as folder:
            make_data.main(folder)
            for table in run.TABLES:
                new = (Path(folder) / f"{table}.csv").read_text(encoding="utf-8")
                old = (make_data.DATA / f"{table}.csv").read_text(encoding="utf-8")
                self.assertTrue(new == old, f"{table}.csv changed")

    def test_spend_and_leads_per_campaign(self):
        spend = defaultdict(float)
        for row in self.csv["ad_spend"]:
            spend[row["campaign_name"]] += float(row["cost"])
        rows = {r["campaign"]: r for r in self.answers["01"]}
        self.assertEqual(len(rows), len(spend) + 1)
        for name, expected in spend.items():
            self.assertAlmostEqual(rows[name]["spend"], expected, places=2)
        self.assertEqual(self.total("01", "leads"), len(self.csv["leads"]))

    def test_kept_first_visits_per_campaign(self):
        for row in self.answers["01"]:
            patients = [p for p, c in self.campaign_of.items() if c == row["campaign"]]
            self.assertEqual(row["new_patients"], len(patients))
            self.assertEqual(row["kept_first_visits"], sum(p in self.first_kept for p in patients))

    def test_first_visit_dates_agree_with_appointments(self):
        for p in self.csv["patients"]:
            if p["patient_id"] in self.campaign_of:
                self.assertEqual(p["first_visit_date"], self.first_kept.get(p["patient_id"], ""))

    def test_patient_value_uses_collected_money_and_full_windows(self):
        last_day = max(p["paid_on"] for p in self.csv["payments"])
        day_365 = {p: str(date.fromisoformat(d) + timedelta(days=365)) for p, d in self.first_kept.items()}
        owner = {c["charge_id"]: c["patient_id"] for c in self.csv["charges"]}
        collected = defaultdict(float)
        for pay in self.csv["payments"]:
            pid = owner[pay["charge_id"]]
            if pid in day_365 and self.first_kept[pid] <= pay["paid_on"] <= day_365[pid]:
                collected[pid] += float(pay["amount"])
        for row in self.answers["03"]:
            kept = [p for p in self.first_kept if self.campaign_of[p] == row["campaign"]]
            full = [p for p in kept if day_365[p] <= last_day]
            self.assertTrue(0 < len(full) < len(kept))
            self.assertEqual((row["kept_patients"], row["full_365_days"], row["in_progress"]),
                             (len(kept), len(full), len(kept) - len(full)))
            money = sum(collected[p] for p in full)
            self.assertAlmostEqual(row["collected_full"], money, places=2)
            self.assertAlmostEqual(row["value_per_patient"], money / len(full), delta=.011)
            self.assertAlmostEqual(row["collected_in_progress"],
                                   sum(collected[p] for p in kept) - money, places=2)

    def test_money_totals(self):
        for column, table, field in [("billed", "charges", "billed_amount"),
                                     ("allowed", "charges", "allowed_amount"),
                                     ("collected", "payments", "amount")]:
            expected = sum(float(row[field]) for row in self.csv[table])
            self.assertAlmostEqual(self.total("04", column), expected, places=2)

    def test_visit_counts(self):
        statuses = [a["status"] for a in self.csv["appointments"]]
        kept, missed = statuses.count("completed"), statuses.count("no_show")
        self.assertEqual(self.total("02", "completed"), kept)
        self.assertEqual(self.total("02", "no_shows"), missed)
        self.assertEqual(self.total("06", "visits"), kept + missed)
        self.assertEqual(self.total("06", "no_shows"), missed)

    def test_lead_match_rate(self):
        total = self.answers["05"][-1]
        matched = sum(lead["patient_id"] != "" for lead in self.csv["leads"])
        self.assertEqual((total["leads"], total["matched"]), (len(self.csv["leads"]), matched))
        self.assertTrue(55 <= total["match_rate_pct"] <= 65)

    def test_cheapest_lead_is_not_the_best_campaign(self):
        paid = [r for r in self.answers["01"] if r["spend"]]
        cheapest_lead = min(paid, key=lambda r: r["cost_per_lead"])["campaign"]
        cheapest_visit = min(paid, key=lambda r: r["cost_per_kept_visit"])["campaign"]
        best_value = max(self.answers["03"], key=lambda r: r["value_per_patient"])["campaign"]
        self.assertNotIn(cheapest_lead, (cheapest_visit, best_value))

    def test_data_is_messy_like_real_data(self):
        self.assertTrue(any(float(p["amount"]) < 0 for p in self.csv["payments"]), "no refund")
        paid = {p["charge_id"] for p in self.csv["payments"]}
        self.assertTrue(any(c["charge_id"] not in paid for c in self.csv["charges"]), "no unpaid charge")
        self.assertIn("rescheduled", {a["status"] for a in self.csv["appointments"]})
        self.assertGreater(self.answers["05"][-1]["repeat_leads"], 0)

    def test_no_personal_details(self):
        personal = re.compile(r"first_name|last_name|patient_name|^name$|email|phone|address|birth_?date|dob")
        for table, rows in self.csv.items():
            for column in rows[0]:
                self.assertIsNone(personal.search(column), f"{table}.{column}")
        for p in self.csv["patients"]:
            self.assertRegex(p["patient_id"], r"^DEMO-\d{5}$")

    def check_load_error(self, table, old, new, message):
        """Copy the data, replace text in one file, and expect a clear error."""
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(make_data.DATA, folder, dirs_exist_ok=True)
            path = Path(folder) / f"{table}.csv"
            path.write_text(path.read_text(encoding="utf-8").replace(old, new, 1), encoding="utf-8")
            with self.assertRaisesRegex(run.DataError, message):
                run.load(folder)

    def test_missing_column_gives_a_clear_error(self):
        self.check_load_error("leads", "campaign_id", "campaign",
                              r"leads\.csv is missing column\(s\): campaign_id")

    def test_wrong_date_format_gives_a_clear_error(self):
        self.check_load_error("ad_spend", "2025-01-01", "1/1/2025", r"ad_spend\.csv line 2: day must be a real date")

    def test_missing_file_gives_a_clear_error(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(run.DataError, r"Missing file: .*patients\.csv"):
                run.load(folder)


if __name__ == "__main__":
    unittest.main()
