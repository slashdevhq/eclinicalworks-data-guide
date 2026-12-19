-- Generic tables for the example. Map your own export to these columns.
-- Dates are text in YYYY-MM-DD form. Money is in dollars.
-- run.py checks every row first. The rules here are a second lock: a bad value
-- stops the load instead of quietly giving a wrong answer later.

CREATE TABLE patients (
  patient_id       TEXT NOT NULL PRIMARY KEY,
  first_visit_date TEXT CHECK (date(first_visit_date) IS first_visit_date),  -- first kept visit, blank if never seen
  location_id      TEXT,
  birth_year_band  TEXT                                                     -- a range, never a birth date
);

-- One row per booking. A rescheduled visit keeps its old row and gets a new one.
CREATE TABLE appointments (
  appointment_id TEXT NOT NULL PRIMARY KEY,
  patient_id     TEXT NOT NULL REFERENCES patients,
  provider_id    TEXT NOT NULL,
  location_id    TEXT NOT NULL,
  service_line   TEXT NOT NULL,
  booked_on      TEXT NOT NULL CHECK (date(booked_on) IS booked_on),
  scheduled_for  TEXT NOT NULL CHECK (date(scheduled_for) IS scheduled_for),
  status         TEXT NOT NULL CHECK (status IN ('completed', 'no_show', 'cancelled', 'rescheduled')),
  is_new_patient INTEGER NOT NULL CHECK (is_new_patient IN (0, 1))          -- 1 until the first kept visit
);

-- A visit can have several charges.
CREATE TABLE charges (
  charge_id      TEXT NOT NULL PRIMARY KEY,
  appointment_id TEXT NOT NULL REFERENCES appointments,
  patient_id     TEXT NOT NULL REFERENCES patients,
  service_date   TEXT NOT NULL CHECK (date(service_date) IS service_date),
  -- billed is the list price. allowed is what can really be collected.
  billed_amount  REAL NOT NULL CHECK (typeof(billed_amount) = 'real' AND billed_amount >= 0),
  allowed_amount REAL NOT NULL CHECK (typeof(allowed_amount) = 'real' AND allowed_amount >= 0)
);

-- A charge can have several payments. Refunds are negative.
CREATE TABLE payments (
  payment_id TEXT NOT NULL PRIMARY KEY,
  charge_id  TEXT NOT NULL REFERENCES charges,
  paid_on    TEXT NOT NULL CHECK (date(paid_on) IS paid_on),
  payer_type TEXT NOT NULL CHECK (payer_type IN ('insurance', 'patient')),
  amount     REAL NOT NULL CHECK (typeof(amount) = 'real')
);

CREATE TABLE leads (
  lead_id     TEXT NOT NULL PRIMARY KEY,
  created_on  TEXT NOT NULL CHECK (date(created_on) IS created_on),
  source      TEXT NOT NULL,
  campaign_id TEXT,                                                         -- blank for unpaid sources, or an ID in ad_spend
  patient_id  TEXT REFERENCES patients                                      -- blank when not matched
);

-- One row per campaign per day. run.py stops if two sources share a campaign_id.
CREATE TABLE ad_spend (
  day           TEXT NOT NULL CHECK (date(day) IS day),
  source        TEXT NOT NULL,
  campaign_id   TEXT NOT NULL,
  campaign_name TEXT NOT NULL,
  clicks        INTEGER NOT NULL CHECK (typeof(clicks) = 'integer' AND clicks >= 0),
  cost          REAL NOT NULL CHECK (typeof(cost) = 'real' AND cost >= 0),
  PRIMARY KEY (day, source, campaign_id)
);

-- One row per new patient, with the campaign that gets the credit.
-- Credit goes to the patient's FIRST lead, if it came in on or before the day
-- they first booked. Later leads and leads from existing patients get none.
-- If two leads came on the same day, the lower lead_id (sorted as text) wins.
-- first_kept_on is the first completed visit, even if an earlier booking was
-- missed or moved. It is blank when the patient never showed up.
CREATE VIEW new_patients AS
WITH bookings AS (
  SELECT patient_id,
         MIN(booked_on) AS first_booked_on,
         MIN(CASE WHEN status = 'completed' THEN scheduled_for END) AS first_kept_on
  FROM appointments
  WHERE is_new_patient = 1
  GROUP BY patient_id
),
ranked_leads AS (
  SELECT l.patient_id, l.campaign_id,
         ROW_NUMBER() OVER (PARTITION BY l.patient_id ORDER BY l.created_on, l.lead_id) AS lead_no
  FROM leads l
  JOIN bookings b ON b.patient_id = l.patient_id AND l.created_on <= b.first_booked_on
)
SELECT b.patient_id, r.campaign_id, b.first_kept_on
FROM bookings b
LEFT JOIN ranked_leads r ON r.patient_id = b.patient_id AND r.lead_no = 1;
