-- How much of the lead list could we tie to a patient?
-- match_rate_pct = leads with a patient_id / all leads, repeats included.
-- An unmatched lead either never booked or could not be recognised. The data cannot say which.
-- repeat_leads: extra matched leads from the same patient within the group.
-- (campaign missing): the source is in ad_spend.csv, but the lead has no campaign_id.
-- Read this first: the lower the match rate, the less the campaign numbers can be trusted.
WITH names AS (
  SELECT campaign_id, MAX(campaign_name) AS campaign FROM ad_spend GROUP BY campaign_id
),
labelled AS (
  SELECT l.source, COALESCE(n.campaign, l.campaign_id,
                          CASE WHEN l.source IN (SELECT source FROM ad_spend)
                               THEN '(campaign missing)' ELSE '(unpaid)' END) AS campaign,
         l.campaign_id, l.patient_id
  FROM leads l
  LEFT JOIN names n ON n.campaign_id = l.campaign_id
),
report AS (
  SELECT 0 AS is_total, source, campaign, campaign_id, patient_id FROM labelled
  UNION ALL
  SELECT 1, 'ALL', '', NULL, patient_id FROM labelled
)
SELECT source,
       campaign,
       COUNT(*)                                          AS leads,
       COUNT(patient_id)                                 AS matched,
       COUNT(*) - COUNT(patient_id)                      AS unmatched,
       COUNT(patient_id) - COUNT(DISTINCT patient_id)    AS repeat_leads,
       ROUND(100.0 * COUNT(patient_id) / COUNT(*), 1)    AS match_rate_pct
FROM report
GROUP BY is_total, source, campaign, campaign_id  -- two IDs with the same name stay apart, as in question 1
ORDER BY is_total, source, campaign, campaign_id;
