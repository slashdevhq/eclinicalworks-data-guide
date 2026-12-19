-- How often do patients not show up, by location and provider?
-- no_show_rate_pct = no_show / (completed + no_show).
-- Cancelled and rescheduled bookings are NOT in the denominator: the slot was released in advance.
SELECT location_id,
       provider_id,
       SUM(status = 'completed')                   AS completed,
       SUM(status = 'no_show')                     AS no_shows,
       SUM(status IN ('cancelled', 'rescheduled')) AS left_out,
       ROUND(100.0 * SUM(status = 'no_show')
             / NULLIF(SUM(status IN ('completed', 'no_show')), 0), 1) AS no_show_rate_pct
FROM appointments
GROUP BY location_id, provider_id
ORDER BY location_id, provider_id;
