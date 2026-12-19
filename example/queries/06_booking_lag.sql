-- Do patients who wait longer for their visit miss it more often?
-- Lag = days from the booking date to the scheduled date of that same booking.
-- A rescheduled visit starts a new lag on the day it was moved.
-- Only completed and no_show bookings count, as in the no-show rate.
-- This shows a pattern, not a cause: campaign, provider and visit type also play a part.
WITH visits AS (
  SELECT status, julianday(scheduled_for) - julianday(booked_on) AS lag_days
  FROM appointments
  WHERE status IN ('completed', 'no_show')
)
SELECT CASE WHEN lag_days <= 2  THEN '0 to 2 days'
            WHEN lag_days <= 7  THEN '3 to 7 days'
            WHEN lag_days <= 14 THEN '8 to 14 days'
            WHEN lag_days <= 30 THEN '15 to 30 days'
            ELSE 'over 30 days' END             AS wait,
       COUNT(*)                                 AS visits,
       SUM(status = 'no_show')                  AS no_shows,
       ROUND(AVG(lag_days), 1)                  AS average_lag_days,
       ROUND(100.0 * SUM(status = 'no_show') / COUNT(*), 1) AS no_show_rate_pct
FROM visits
GROUP BY wait
ORDER BY MIN(lag_days);
