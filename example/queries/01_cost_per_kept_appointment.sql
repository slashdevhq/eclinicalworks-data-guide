-- What does a kept first appointment cost, per campaign?
-- leads: every form or call in the list, repeats included, as ad platforms count them.
-- new_patients: new patients credited to the campaign (rule: see new_patients in schema.sql).
-- kept_first_visits: those who completed a first visit, at any later date.
-- Leads that could not be matched to a patient make the real cost look higher than it is.
-- '' stands for no campaign. A real ID can't be blank, because run.py loads blanks as NULL.
-- Spend, leads and patients are each summed per campaign BEFORE the join, so no row is counted twice.
WITH spend AS (
  SELECT campaign_id, MAX(campaign_name) AS campaign, SUM(cost) AS spend
  FROM ad_spend GROUP BY campaign_id
),
lead_counts AS (
  SELECT COALESCE(campaign_id, '') AS campaign_id, COUNT(*) AS leads
  FROM leads GROUP BY 1
),
patient_counts AS (
  SELECT COALESCE(campaign_id, '') AS campaign_id,
         COUNT(*) AS new_patients, COUNT(first_kept_on) AS kept
  FROM new_patients GROUP BY 1
),
campaigns AS (
  SELECT campaign_id FROM spend
  UNION SELECT campaign_id FROM lead_counts
  UNION SELECT campaign_id FROM patient_counts
)
SELECT CASE WHEN c.campaign_id = '' THEN '(no paid campaign)'
            ELSE COALESCE(s.campaign, c.campaign_id) END AS campaign,
       ROUND(s.spend, 2)                                 AS spend,
       COALESCE(l.leads, 0)                              AS leads,
       COALESCE(p.new_patients, 0)                       AS new_patients,
       COALESCE(p.kept, 0)                               AS kept_first_visits,
       ROUND(s.spend / NULLIF(l.leads, 0), 2)            AS cost_per_lead,
       ROUND(s.spend / NULLIF(p.kept, 0), 2)             AS cost_per_kept_visit
FROM campaigns c
LEFT JOIN spend s          ON s.campaign_id = c.campaign_id
LEFT JOIN lead_counts l    ON l.campaign_id = c.campaign_id
LEFT JOIN patient_counts p ON p.campaign_id = c.campaign_id
ORDER BY cost_per_kept_visit IS NULL, cost_per_kept_visit;
