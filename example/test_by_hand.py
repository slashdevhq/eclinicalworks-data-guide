"""Eight made-up patients, small enough to work out every answer by hand.

The expected rows below were written from the notes next to them, not copied
from the program. Run with: python3 -m unittest discover -s example
"""
import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import run

# P1  two campaigns: Knee on Jan 3, then Skin on Jan 4. Booked Jan 5, missed it, kept Jan 15. Knee gets the credit.
# P2  clicked Skin on Jan 20, ten days AFTER booking, so no campaign gets the credit.
# P3  sent the Skin form twice, then never showed up.
# P4  Skin. First visit Feb 9, so 365 days run to Feb 8, 2025, after the data ends: still in progress.
# P5  a patient since 2022 who clicked Knee: a matched lead, but not a new patient.
# P6  Knee. Cancelled and never came.
# P7  Knee and Skin on the same day, and booked that day too. The lower lead ID wins: L10, Knee.
#     Kept the visit and never paid: counts as 0 in the average.
# P8  booked Jan 2 and cancelled, clicked Skin on Jan 3, then booked again. The lead came AFTER the first
#     booking, so no campaign gets the credit. Paid a deposit before the visit: not part of the value.
FILES = {
    "patients": """\
patient_id,first_visit_date,location_id,birth_year_band
P1,2024-01-15,LOC-A,1960-1969
P2,2024-01-24,LOC-B,1970-1979
P3,,LOC-B,1980-1989
P4,2024-02-09,LOC-B,1990-1999
P5,2022-05-02,LOC-A,1950-1959
P6,,LOC-B,1960-1969
P7,2024-01-13,LOC-A,1970-1979
P8,2024-01-08,LOC-B,1980-1989
""",
    "appointments": """\
appointment_id,patient_id,provider_id,location_id,service_line,booked_on,scheduled_for,status,is_new_patient
A1,P1,PRV-1,LOC-A,knee,2024-01-05,2024-01-07,no_show,1
A2,P1,PRV-1,LOC-A,knee,2024-01-08,2024-01-15,completed,1
A3,P2,PRV-2,LOC-B,skin,2024-01-10,2024-01-24,completed,1
A4,P3,PRV-2,LOC-B,skin,2024-01-08,2024-02-07,no_show,1
A5,P4,PRV-2,LOC-B,skin,2024-01-09,2024-02-09,completed,1
A6,P5,PRV-2,LOC-A,primary,2024-02-01,2024-02-11,completed,0
A7,P6,PRV-2,LOC-B,knee,2024-01-12,2024-01-20,cancelled,1
A8,P1,PRV-1,LOC-A,knee,2024-01-15,2024-01-16,completed,0
A9,P1,PRV-1,LOC-A,knee,2024-01-16,2024-01-30,rescheduled,0
A10,P5,PRV-1,LOC-A,primary,2024-02-20,2024-02-20,completed,0
A11,P7,PRV-1,LOC-A,knee,2024-01-12,2024-01-13,completed,1
A12,P8,PRV-2,LOC-B,skin,2024-01-02,2024-01-04,cancelled,1
A13,P8,PRV-2,LOC-B,skin,2024-01-05,2024-01-08,completed,1
A14,P5,PRV-2,LOC-A,primary,2024-02-20,2024-02-28,no_show,0
A15,P5,PRV-2,LOC-A,primary,2024-03-01,2024-03-16,completed,0
""",
    # A2 has two charges, and C1 has two payments: joining them carelessly counts money twice.
    "charges": """\
charge_id,appointment_id,patient_id,service_date,billed_amount,allowed_amount
C1,A2,P1,2024-01-15,200.00,120.00
C2,A2,P1,2024-01-15,50.00,40.00
C3,A3,P2,2024-01-24,300.00,150.00
C4,A5,P4,2024-02-09,80.00,60.00
C5,A6,P5,2024-02-11,100.00,70.00
C6,A10,P5,2024-02-20,90.00,65.00
C7,A11,P7,2024-01-13,120.00,75.00
C8,A13,P8,2024-01-08,100.00,60.00
""",
    # P1's day 365 is 2025-01-14. Y3 is paid that day and counts. Y4 is one day late and doesn't.
    # Y9 is P8's deposit, paid three days before the first visit.
    "payments": """\
payment_id,charge_id,paid_on,payer_type,amount
Y1,C1,2024-02-10,insurance,80.00
Y2,C1,2024-02-11,patient,30.00
Y3,C2,2025-01-14,patient,10.00
Y4,C2,2025-01-15,patient,20.00
Y5,C3,2024-02-20,insurance,150.00
Y6,C3,2024-03-01,insurance,-25.00
Y7,C4,2024-02-09,patient,45.00
Y8,C5,2025-01-31,insurance,55.00
Y9,C8,2024-01-05,patient,15.00
Y10,C8,2024-02-01,insurance,45.00
""",
    # Lead IDs are out of date order on purpose: credit must follow the date.
    "leads": """\
lead_id,created_on,source,campaign_id,patient_id
L2,2024-01-03,search_ads,KNEE,P1
L1,2024-01-04,social_ads,SKIN,P1
L3,2024-01-20,social_ads,SKIN,P2
L4,2024-01-05,social_ads,SKIN,P3
L5,2024-01-06,social_ads,SKIN,P3
L6,2024-01-07,social_ads,SKIN,P4
L7,2024-01-10,search_ads,KNEE,P5
L8,2024-01-08,search_ads,KNEE,
L9,2024-01-09,referral,,
L14,2024-01-12,social_ads,SKIN,P7
L10,2024-01-12,search_ads,KNEE,P7
L11,2024-01-11,search_ads,KNEE,P6
L12,2024-01-22,referral,,P2
L13,2024-01-12,social_ads,SKIN,
L15,2024-01-03,social_ads,SKIN,P8
L16,2024-01-15,search_ads,,
""",
    "ad_spend": """\
day,source,campaign_id,campaign_name,clicks,cost
2024-01-01,search_ads,KNEE,Knee Search,10,100.00
2024-01-02,search_ads,KNEE,Knee Search,5,50.50
2024-01-01,social_ads,SKIN,Skin Promo,40,60.00
""",
}

EXPECTED = {
    # Knee: 150.50 / 5 leads = 30.10, and 150.50 / 2 kept (P1, P7; not P6) = 75.25.
    # Skin: 60 / 8 leads = 7.50, and 60 / 1 kept (P4; not P3) = 60.00.
    # No campaign: leads L9 L12 L16, patients P2 and P8.
    "01": (["campaign", "spend", "leads", "new_patients", "kept_first_visits", "cost_per_lead", "cost_per_kept_visit"],
           [("Skin Promo", 60.00, 8, 2, 1, 7.50, 60.00),
            ("Knee Search", 150.50, 5, 3, 2, 30.10, 75.25),
            ("(no paid campaign)", None, 3, 2, 2, None, None)]),
    # LOC-A, PRV-1: A2 A8 A10 A11 kept, A1 missed, A9 moved. 1 / 5 = 20%.
    # LOC-A, PRV-2: A6 A15 kept, A14 missed. 1 / 3 = 33.3%.
    # LOC-B, PRV-2: A3 A5 A13 kept, A4 missed, A7 A12 cancelled. 1 / 4 = 25%.
    "02": (["location_id", "provider_id", "completed", "no_shows", "left_out", "no_show_rate_pct"],
           [("LOC-A", "PRV-1", 4, 1, 1, 20.0),
            ("LOC-A", "PRV-2", 2, 1, 0, 33.3),
            ("LOC-B", "PRV-2", 3, 1, 2, 25.0)]),
    # No campaign: P2 paid 150 - 25 refund = 125, P8 paid 45 after the visit, so 170 / 2 = 85.
    # Knee: P1 paid 80 + 30 + 10 = 120, P7 paid 0, so 120 / 2 = 60.
    # Skin: only P4, still in progress, so there is no average yet.
    "03": (["campaign", "kept_patients", "full_365_days", "in_progress", "collected_full", "value_per_patient",
            "collected_in_progress"],
           [("(no paid campaign)", 2, 2, 0, 170.00, 85.00, 0.00),
            ("Knee Search", 2, 2, 0, 120.00, 60.00, 0.00),
            ("Skin Promo", 1, 0, 1, 0.00, None, 45.00)]),
    # skin: C3 C4 C8. Collected 125 + 45 + 60 = 230 of 270 allowed, 40 left, 85.2%. The deposit counts here.
    # knee: C1 C2 C7. Collected 80 + 30 + 10 + 20 = 140 of 235 allowed, 95 left, 59.6%.
    # primary: C5 C6. Collected 55 of 135 allowed, 80 left, 40.7%.
    "04": (["service_line", "charges", "billed", "allowed", "collected", "outstanding", "collected_of_allowed_pct"],
           [("skin", 3, 480.00, 270.00, 230.00, 40.00, 85.2),
            ("knee", 3, 370.00, 235.00, 140.00, 95.00, 59.6),
            ("primary", 2, 190.00, 135.00, 55.00, 80.00, 40.7)]),
    # ALL: 12 matched leads from 8 patients = 4 repeats (P1, P2, P3 and P7 twice each).
    # L16 came from a paid source without a campaign, so it is not called unpaid.
    "05": (["source", "campaign", "leads", "matched", "unmatched", "repeat_leads", "match_rate_pct"],
           [("referral", "(unpaid)", 2, 1, 1, 0, 50.0),
            ("search_ads", "(campaign missing)", 1, 0, 1, 0, 0.0),
            ("search_ads", "Knee Search", 5, 4, 1, 0, 80.0),
            ("social_ads", "Skin Promo", 8, 7, 1, 1, 87.5),
            ("ALL", "", 16, 12, 4, 4, 75.0)]),
    # Days waited, with visits on both sides of every limit:
    # A1 2 (missed), A8 1, A10 0, A11 1 | A2 7, A13 3 | A3 14, A6 10, A14 8 (missed) | A4 30 (missed), A15 15 | A5 31.
    "06": (["wait", "visits", "no_shows", "average_lag_days", "no_show_rate_pct"],
           [("0 to 2 days", 4, 1, 1.0, 25.0),
            ("3 to 7 days", 2, 0, 5.0, 0.0),
            ("8 to 14 days", 3, 1, 10.7, 33.3),
            ("15 to 30 days", 2, 1, 22.5, 50.0),
            ("over 30 days", 1, 0, 31.0, 0.0)]),
}


@contextlib.contextmanager
def folder_with(table=None, old="", new=""):
    """Write the six files to a temporary folder, with one piece of text replaced."""
    with tempfile.TemporaryDirectory() as folder:
        for name, text in FILES.items():
            if name == table:
                assert text.count(old) == 1, f"{old!r} must appear exactly once in {name}"
                text = text.replace(old, new)
            (Path(folder) / f"{name}.csv").write_text(text, encoding="utf-8")
        yield folder


class AnswersByHand(unittest.TestCase):
    maxDiff = None

    def check(self, number):
        with folder_with() as folder:
            db = run.load(folder)
        self.addCleanup(db.close)
        path, = (run.HERE / "queries").glob(f"{number}_*.sql")
        _, columns, rows = run.run_query(db, path)
        self.assertEqual((columns, rows), EXPECTED[number])

    def test_01_cost_per_kept_appointment(self):
        self.check("01")

    def test_02_no_show_rate(self):
        self.check("02")

    def test_03_patient_value(self):
        self.check("03")

    def test_04_collections(self):
        self.check("04")

    def test_05_lead_match_rate(self):
        self.check("05")

    def test_06_booking_lag(self):
        self.check("06")

    def test_output_shows_row_counts_and_data_end(self):
        with folder_with() as folder, mock.patch("sys.argv", ["run.py", "--csv", folder]):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                run.main()
        for table, rows in [("patients", 8), ("appointments", 15), ("charges", 8),
                            ("payments", 10), ("leads", 16), ("ad_spend", 3)]:
            self.assertRegex(out.getvalue(), rf"(?m)^  {table}\.csv +{rows}$")
        self.assertIn("The data ends on 2025-01-31", out.getvalue())
        # The missing-campaign warning shows at the top and again under questions 1 and 3 only.
        top, *answers = re.split(r"(?m)^0\d\. ", out.getvalue())
        warning = "Warning: 1 lead(s) from a paid source have no campaign_id"
        self.assertEqual([warning in part for part in (top, *answers)],
                         [True, True, False, True, False, False, False])
        self.assertIn("the cost per kept visit may be too", answers[0])
        self.assertIn("the patient counts and values above may be wrong", answers[2])

    def test_two_campaigns_with_the_same_name_stay_apart(self):
        spend = FILES["ad_spend"] + "2024-01-01,search_ads,KNEE2,Knee Search,1,20.00\n"
        with folder_with("ad_spend", FILES["ad_spend"], spend) as folder:
            path = Path(folder) / "leads.csv"
            path.write_text(FILES["leads"] + "L17,2024-01-02,search_ads,KNEE2,\n", encoding="utf-8")
            db = run.load(folder)
        self.addCleanup(db.close)
        for number, name_column, leads_column in [("01", 0, 2), ("05", 1, 2)]:
            path, = (run.HERE / "queries").glob(f"{number}_*.sql")
            rows = run.run_query(db, path)[2]
            self.assertEqual(sorted(r[leads_column] for r in rows if r[name_column] == "Knee Search"), [1, 5])

    def test_campaign_called_none_is_a_real_campaign(self):
        with folder_with() as folder:
            for name in ("leads", "ad_spend"):
                path = Path(folder) / f"{name}.csv"
                path.write_text(path.read_text(encoding="utf-8").replace("KNEE", "none"), encoding="utf-8")
            db = run.load(folder)
        self.addCleanup(db.close)
        for number in ("01", "03", "05"):
            path, = (run.HERE / "queries").glob(f"{number}_*.sql")
            self.assertEqual(run.run_query(db, path)[2], EXPECTED[number][1])

    def test_campaign_without_spend_can_have_a_zero_cost_row(self):
        spend = FILES["ad_spend"] + "2024-01-01,email,MAIL,Newsletter,0,0.00\n"
        with folder_with("ad_spend", FILES["ad_spend"], spend) as folder:
            path = Path(folder) / "leads.csv"
            path.write_text(FILES["leads"] + "L17,2024-01-02,email,MAIL,\n", encoding="utf-8")
            db = run.load(folder)
        self.addCleanup(db.close)
        path, = (run.HERE / "queries").glob("01_*.sql")
        self.assertIn(("Newsletter", 0.0, 1, 0, 0, 0.0, None), run.run_query(db, path)[2])


class BadFilesStop(unittest.TestCase):
    """Each broken file must stop the load with the file, the line and the reason."""

    def stops(self, table, old, new, message, today=None):
        with folder_with(table, old, new) as folder:
            with self.assertRaises(run.DataError) as caught:
                run.load(folder, today)
        self.assertRegex(str(caught.exception), "^" + re.escape(f"{table}.csv line ") + message)

    def test_unclosed_quote(self):
        self.stops("payments", "insurance,80.00", 'insurance,"80.00', "2: .*quote that is never closed")

    def test_unclosed_quote_that_a_later_row_closes(self):
        self.stops("ad_spend", "Knee Search,10,100.00\n2024-01-02,search_ads,KNEE,Knee Search,5",
                   '"Knee Search,10,100.00\n2024-01-02,search_ads,KNEE,Knee Search",5', "2: .*quote")

    def test_line_break_inside_a_value(self):
        self.stops("ad_spend", "Skin Promo", '"Skin\nPromo"', "4: .*line break inside a value")

    def test_very_long_value(self):
        self.stops("ad_spend", "Skin Promo", "x" * 200_000, "4: can't read this row")

    def test_amount_with_a_comma(self):
        self.stops("payments", "insurance,80.00", "insurance,1,151.37", "2: 6 values, but the header has 5")
        self.stops("payments", "insurance,80.00", 'insurance,"1,151.37"', "2: amount must be a plain number")

    def test_short_and_long_rows(self):
        self.stops("leads", "SKIN,P4", "SKIN", "7: 4 values, but the header has 5")
        self.stops("leads", "SKIN,P4", "SKIN,P4,extra", "7: 6 values, but the header has 5")

    def test_numbers_that_are_not_plain(self):
        for bad in ["1e999", "NaN", "inf", "$60", "9" * 400]:
            with self.subTest(bad[:9]):
                self.stops("ad_spend", "60.00", bad, "4: cost must be a plain number")
        self.stops("ad_spend", "40,60.00", "4.5,60.00", "4: clicks must be a whole number")

    def test_negative_ad_spend(self):
        self.stops("ad_spend", "60.00", "-60.00", "4: cost can't be negative")
        self.stops("ad_spend", "40,60.00", "-40,60.00", "4: clicks can't be negative")

    def test_dates(self):
        self.stops("payments", "2024-02-11", "2024-02-30", "3: paid_on must be a real date")
        self.stops("payments", "2024-02-11", "02/11/2024", "3: paid_on must be a real date")

    def test_future_dates(self):
        self.stops("payments", "2025-01-31", "2035-01-31", "9: paid_on is after today", today="2025-02-01")
        self.stops("appointments", "2024-02-20,completed", "2025-02-02,completed",
                   "11: .*visit is dated after today", today="2025-02-01")
        with folder_with() as folder:
            run.load(folder, today="2025-01-31").close()  # a payment made today is fine
        with folder_with("appointments", "2024-01-20,cancelled", "2025-03-01,cancelled") as folder:
            run.load(folder, today="2025-02-01").close()  # so is cancelling a visit planned for next month

    def test_booked_after_the_visit(self):
        self.stops("appointments", "2024-02-01,2024-02-11", "2024-02-12,2024-02-11", "7: booked_on is after")

    def test_ids_must_exist(self):
        self.stops("appointments", "A6,P5", "A6,P99", "7: FOREIGN KEY .*not in the other file")
        self.stops("charges", "C5,A6", "C5,A99", "6: FOREIGN KEY")
        self.stops("payments", "Y8,C5", "Y8,C99", "9: FOREIGN KEY")
        self.stops("leads", "SKIN,P4", "SKIN,P99", "7: FOREIGN KEY")

    def test_ids_must_be_present_and_unique(self):
        self.stops("payments", "Y8,C5", ",C5", "9: NOT NULL")
        self.stops("payments", "Y8,C5", "Y7,C5", "9: UNIQUE")

    def test_charge_on_another_patients_visit(self):
        self.stops("charges", "C5,A6,P5", "C5,A6,P1", "6: patient_id is not the patient on this visit")

    def test_new_patient_flag_must_agree_with_first_visit(self):
        old_patient, first_visit = "2024-02-20,completed,0", "2024-02-09,completed,1"
        self.stops("appointments", old_patient, "2024-02-20,completed,1", "11: is_new_patient is 1, but")
        self.stops("appointments", first_visit, "2024-02-09,completed,0", "6: .*but is_new_patient is 0")
        self.stops("appointments", "2024-02-07,no_show,1", "2024-02-07,no_show,0", "5: is_new_patient is 0, but")
        self.stops("patients", "P4,2024-02-09", "P4,", "5: first_visit_date is not")
        self.stops("patients", "P6,", "P6,2024-01-25", "7: first_visit_date is not")

    def test_two_platforms_with_the_same_campaign_id(self):
        for day in ("2024-01-01", "2024-01-09"):  # the same day as the other platform, and another day
            self.stops("ad_spend", "2024-01-01,social_ads,SKIN", f"{day},social_ads,KNEE",
                       "4: this campaign_id is already used by another source")
        self.stops("leads", "search_ads,KNEE,P5", "social_ads,KNEE,P5", "8: source is not the one")

    def test_lead_campaign_must_be_in_ad_spend(self):
        self.stops("leads", "SKIN,P4", "EMAIL,P4", "7: campaign_id 'EMAIL' is not in ad_spend.csv.*cost 0")
        for typo in ("skin", "S KIN", "Skin"):
            self.stops("leads", "SKIN,P4", f"{typo},P4", f"7: campaign_id '{typo}' .*Did you mean 'SKIN'")

    def test_one_campaign_spelled_two_ways_in_ad_spend(self):
        self.stops("ad_spend", "2024-01-02,search_ads,KNEE", "2024-01-02,search_ads,knee",
                   "3: campaign_id 'knee' is also written 'KNEE'")

    def test_ad_spend_split_by_device(self):
        self.stops("ad_spend", "2024-01-02,", "2024-01-01,", "3: .*add it up to one row per campaign per day")

    def test_blank_day_in_ad_spend(self):
        self.stops("ad_spend", "2024-01-02,", ",", r"3: NOT NULL constraint failed: ad_spend\.day$")

    def test_source_spelled_two_ways(self):
        for typo in ("Search_Ads", "search _ads", "Search Ads", "search-ads", "SearchAds", "search_ad", "search.ads"):
            self.stops("leads", "search_ads,,", f"{typo},,", f"17: source '{typo}' is written 'search_ads'")
        self.stops("ad_spend", "2024-01-02,search_ads", "2024-01-02,Search_Ads",
                   "3: source 'Search_Ads' is also written 'search_ads'")
        self.stops("ad_spend", "2024-01-02,search_ads", "2024-01-02,search-ad",
                   "3: source 'search-ad' is also written 'search_ads'")

    def test_negative_charges(self):
        self.stops("charges", "90.00,65.00", "90.00,-65.00", "7: allowed_amount can't be negative")
        self.stops("charges", "90.00,65.00", "-90.00,65.00", "7: billed_amount can't be negative")

    def test_header_problems(self):
        with folder_with("payments", "payer_type,amount", "payer_type,amount,amount") as folder:
            with self.assertRaisesRegex(run.DataError, "more than one column called: amount"):
                run.load(folder)
        rows = FILES["leads"].split("\n", 1)[1]
        with folder_with("leads", rows, "\n\n") as folder:
            with self.assertRaisesRegex(run.DataError, r"leads\.csv has no rows"):
                run.load(folder)

    def test_windows_line_endings_and_quotes_are_fine(self):
        with folder_with("ad_spend", "Skin Promo", '"Skin, ""Summer"" Promo"') as folder:
            for path in Path(folder).glob("*.csv"):
                path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes().replace(b"\n", b"\r\n"))
            db = run.load(folder)
        self.addCleanup(db.close)
        self.assertEqual(db.execute("SELECT campaign_name FROM ad_spend WHERE cost = 60").fetchall(),
                         [('Skin, "Summer" Promo',)])


if __name__ == "__main__":
    unittest.main()
