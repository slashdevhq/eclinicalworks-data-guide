"""Make the demo CSVs. Every number and every patient here is invented.

Leads and ad spend cover calendar 2025. Visits and payments run through
DATA_END, so patients first seen early enough have a full 365 days of payments
and later ones do not. That gap is on purpose: real data has it too.
"""
import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

START, YEAR_END, DATA_END = date(2025, 1, 1), date(2025, 12, 31), date(2026, 9, 30)
DATA = Path(__file__).parent / "data"

# id, source, name, service line, leads, cost per lead, match rate, no-show base, loyalty
# The lesson: "Skin Check Promo" buys the cheapest leads, but few of them book,
# fewer show up, and they rarely come back.
CAMPAIGNS = [
    ("CMP-1", "search_ads", "Primary Care Search", "primary_care", 300, 41, .70, .07, 1.0),
    ("CMP-2", "search_ads", "Dermatology Search", "dermatology", 190, 66, .72, .08, 1.0),
    ("CMP-3", "search_ads", "Physical Therapy Search", "physical_therapy", 150, 74, .72, .07, 1.0),
    ("CMP-4", "social_ads", "Skin Check Promo", "dermatology", 380, 19, .38, .45, 0.3),
    ("CMP-5", "social_ads", "New In Town", "primary_care", 190, 31, .56, .16, 0.8),
]
UNPAID = [("organic_search", 130, .66), ("referral", 90, .80), ("website", 60, .60)]

# service line: billed, allowed share, days between visits, chance of another visit
SERVICES = {
    "primary_care": (190, .62, (45, 130), .74),
    "dermatology": (260, .58, (30, 110), .62),
    "physical_therapy": (150, .66, (5, 12), .86),
}
PROVIDERS = {
    ("primary_care", "LOC-A"): "PRV-1", ("primary_care", "LOC-B"): "PRV-2",
    ("dermatology", "LOC-A"): "PRV-3", ("dermatology", "LOC-B"): "PRV-4",
    ("physical_therapy", "LOC-A"): "PRV-5", ("physical_therapy", "LOC-B"): "PRV-5",
}
NO_SHOW_FACTOR = {"PRV-1": .8, "PRV-2": 1.3, "PRV-3": .9, "PRV-4": 1.2, "PRV-5": 1.0}

COLUMNS = {
    "patients": "patient_id first_visit_date location_id birth_year_band",
    "appointments": "appointment_id patient_id provider_id location_id service_line "
                    "booked_on scheduled_for status is_new_patient",
    "charges": "charge_id appointment_id patient_id service_date billed_amount allowed_amount",
    "payments": "payment_id charge_id paid_on payer_type amount",
    "leads": "lead_id created_on source campaign_id patient_id",
    "ad_spend": "day source campaign_id campaign_name clicks cost",
}


def weekday(day):
    """Move a Saturday or Sunday to the next Monday."""
    return day + timedelta(days=7 - day.weekday()) if day.weekday() > 4 else day


class Practice:
    def __init__(self, seed=2025):
        self.rng = random.Random(seed)
        self.rows = {table: [] for table in COLUMNS}

    def chance(self, p):
        return self.rng.random() < p

    def days(self, low, high):
        return timedelta(days=self.rng.randint(low, high))

    def add(self, table, prefix, *values):
        """Append a row with the next ID and return that ID."""
        new_id = f"{prefix}-{len(self.rows[table]) + 1:05d}"
        self.rows[table].append([new_id, *values])
        return new_id

    def add_patient(self, first_visit=None):
        location = "LOC-A" if self.chance(.58) else "LOC-B"
        decade = self.rng.choice([1940, 1950, 1960, 1970, 1980, 1990, 2000])
        self.add("patients", "DEMO", first_visit, location, f"{decade}-{decade + 9}")
        return self.rows["patients"][-1]

    def visit(self, patient, service, booked, wait, no_show, is_new):
        """Book until the visit is kept or given up. Return the kept date or None."""
        provider = PROVIDERS[service, patient[2]]
        while True:
            day = weekday(booked + wait)
            if day > DATA_END:
                return None
            lag = (day - booked).days
            p_miss = min(.75, no_show * NO_SHOW_FACTOR[provider] * (.6 + min(lag, 60) / 30))
            roll = self.rng.random()
            status = ("rescheduled" if roll < .07 else "cancelled" if roll < .12
                      else "no_show" if roll < .12 + .88 * p_miss else "completed")
            appointment = self.add("appointments", "APT", patient[0], provider, patient[2],
                                   service, booked, day, status, is_new)
            if status == "completed":
                self.bill(appointment, patient[0], service, day)
                return day
            if status == "rescheduled":
                booked += self.days(0, lag)
            elif self.chance(.4):
                booked = day + self.days(1, 10)
            else:
                return None
            wait = self.days(2, 20)

    def bill(self, appointment, patient_id, service, day):
        price, allowed_share, _, _ = SERVICES[service]
        if self.chance(.02):
            return  # a visit nobody billed
        for _ in range(2 if self.chance(.2) else 1):
            billed = round(price * self.rng.uniform(.7, 1.5), 2)
            allowed = round(billed * allowed_share * self.rng.uniform(.9, 1.1), 2)
            charge = self.add("charges", "CHG", appointment, patient_id, day, billed, allowed)
            insurance = round(allowed * .8, 2) if self.chance(.93) else 0  # the rest self-pay
            if insurance and self.chance(.93):  # else the claim was denied
                self.pay(charge, day + self.days(14, 55), "insurance", insurance)
            if self.chance(.84):  # else the patient never paid
                share = round(allowed - insurance, 2)
                paid_on = day + self.days(0, 50)
                self.pay(charge, paid_on, "patient", share)
                if self.chance(.012):  # paid twice by mistake, then refunded
                    self.pay(charge, paid_on + timedelta(days=3), "patient", share)
                    self.pay(charge, paid_on + timedelta(days=17), "patient", -share)

    def pay(self, charge, day, payer, amount):
        if day <= DATA_END:
            self.add("payments", "PAY", charge, day, payer, amount)

    def follow_ups(self, patient, service, last, loyalty):
        _, _, (low, high), p_return = SERVICES[service]
        while self.chance(p_return * loyalty):
            gap = self.days(low, high)
            booked = last + self.days(0, min(gap.days, 20))
            kept = self.visit(patient, service, booked, last + gap - booked, .07, 0)
            if kept is None:
                return
            last = kept

    def new_patient(self, day, service, no_show, loyalty):
        patient = self.add_patient()
        booked = day + self.days(0, 4)
        wait = self.days(0, self.rng.choice([5, 14, 30, 45]))
        first = self.visit(patient, service, booked, wait, no_show, 1)
        if first:
            patient[1] = first
            self.follow_ups(patient, service, first, loyalty)
        return patient[0]

    def any_service(self):
        return self.rng.choice(["primary_care", "primary_care", "dermatology", "physical_therapy"])

    def ad_spend(self):
        for n in range(365):
            for cid, source, name, _, leads, cost_per_lead, *_ in CAMPAIGNS:
                cost = round(leads * cost_per_lead / 365 * self.rng.uniform(.6, 1.4), 2)
                clicks = round(cost / (1.4 if source == "social_ads" else 4.5) * self.rng.uniform(.8, 1.2))
                self.rows["ad_spend"].append([START + timedelta(days=n), source, cid, name, clicks, cost])

    def build(self):
        self.ad_spend()

        # Patients the practice already had before 2025.
        for _ in range(330):
            patient = self.add_patient(weekday(date(2022, 1, 3) + self.days(0, 1000)))
            self.follow_ups(patient, self.any_service(), START + self.days(0, 120), 1.0)
        existing = [p[0] for p in self.rows["patients"]]

        # Everyone who got in touch in 2025, in date order.
        contacts = []
        for cid, source, _, service, leads, _, match, no_show, loyalty in CAMPAIGNS:
            contacts += [(START + self.days(0, 364), source, cid, service, match, no_show, loyalty)
                         for _ in range(leads)]
        for source, leads, match in UNPAID:
            contacts += [(START + self.days(0, 364), source, None, None, match, .09, 1.0)
                         for _ in range(leads)]
        # New patients with no lead on file: walk-ins, and leads that were never matched.
        contacts += [(START + self.days(0, 364), None, None, None, 1, .09, 1.0) for _ in range(320)]
        contacts.sort(key=lambda c: c[0])

        leads = []
        for day, source, cid, service, match, no_show, loyalty in contacts:
            patient_id = None
            if source and self.chance(.03):
                patient_id = self.rng.choice(existing)  # an existing patient clicked an ad
            elif self.chance(match):
                patient_id = self.new_patient(day, service or self.any_service(), no_show, loyalty)
            if source:
                leads.append([day, source, cid, patient_id])
                again = day + self.days(0, 9)
                if self.chance(.07) and again <= YEAR_END:  # the same person sends the form twice
                    leads.append([again, source, cid, patient_id])
        for lead in sorted(leads, key=lambda row: row[0]):
            self.add("leads", "LEAD", *lead)
        return self.rows


def text(value):
    if value is None:
        return ""
    return f"{value:.2f}" if isinstance(value, float) else str(value)


def main(folder=DATA):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for table, rows in Practice().build().items():
        with open(folder / f"{table}.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(COLUMNS[table].split())
            writer.writerows([text(v) for v in row] for row in rows)


if __name__ == "__main__":
    main(*sys.argv[1:2])
