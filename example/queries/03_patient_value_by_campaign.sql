-- What is a new patient worth in the first 365 days, per campaign?
-- Value = money COLLECTED (not billed), refunds subtracted, from the first kept visit through day 365.
-- Money paid before that visit, such as a deposit, is not counted.
-- Only patients who kept a first visit count. Those who paid nothing count as 0.
-- The data ends on the last payment date. One payment with a wrong late date would change every
-- figure here, so run.py prints that date and stops on any payment dated after today.
-- Patients whose 365 days run past that date are still in progress: they are counted separately and kept OUT of the average, because
-- including them would make recent campaigns look worse than they are.
WITH data_end AS (
  SELECT MAX(paid_on) AS last_day FROM payments
),
kept AS (
  SELECT patient_id, COALESCE(campaign_id, '') AS campaign_id, first_kept_on,
         date(first_kept_on, '+365 days') <= (SELECT last_day FROM data_end) AS is_complete
  FROM new_patients
  WHERE first_kept_on IS NOT NULL
),
collected AS (  -- one row per patient
  SELECT k.patient_id, SUM(p.amount) AS amount
  FROM kept k
  JOIN charges c  ON c.patient_id = k.patient_id
  JOIN payments p ON p.charge_id = c.charge_id
  WHERE p.paid_on BETWEEN k.first_kept_on AND date(k.first_kept_on, '+365 days')
  GROUP BY k.patient_id
),
names AS (
  SELECT campaign_id, MAX(campaign_name) AS campaign FROM ad_spend GROUP BY campaign_id
)
SELECT CASE WHEN k.campaign_id = '' THEN '(no paid campaign)'
            ELSE COALESCE(n.campaign, k.campaign_id) END     AS campaign,
       COUNT(*)                                              AS kept_patients,
       SUM(k.is_complete)                                    AS full_365_days,
       SUM(NOT k.is_complete)                                AS in_progress,
       ROUND(SUM(CASE WHEN k.is_complete THEN COALESCE(m.amount, 0) ELSE 0 END), 2) AS collected_full,
       ROUND(AVG(CASE WHEN k.is_complete THEN COALESCE(m.amount, 0) END), 2) AS value_per_patient,
       ROUND(SUM(CASE WHEN k.is_complete THEN 0 ELSE COALESCE(m.amount, 0) END), 2) AS collected_in_progress
FROM kept k
LEFT JOIN collected m ON m.patient_id = k.patient_id
LEFT JOIN names n     ON n.campaign_id = k.campaign_id
GROUP BY k.campaign_id
ORDER BY value_per_patient DESC;
