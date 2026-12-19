-- How much of what we bill do we collect, by service line?
-- billed: list price. allowed: what the payer contract lets you collect.
-- collected: all payments so far, refunds subtracted. outstanding: allowed minus collected.
-- Outstanding includes recent claims still being paid and old ones that may never be.
-- Payments are summed per charge first, so a charge with two payments is not billed twice.
WITH paid AS (
  SELECT charge_id, SUM(amount) AS collected FROM payments GROUP BY charge_id
)
SELECT a.service_line,
       COUNT(*)                                                      AS charges,
       ROUND(SUM(c.billed_amount), 2)                                AS billed,
       ROUND(SUM(c.allowed_amount), 2)                               AS allowed,
       ROUND(SUM(COALESCE(p.collected, 0)), 2)                       AS collected,
       ROUND(SUM(c.allowed_amount - COALESCE(p.collected, 0)), 2)    AS outstanding,
       ROUND(100.0 * SUM(COALESCE(p.collected, 0))
             / NULLIF(SUM(c.allowed_amount), 0), 1)                  AS collected_of_allowed_pct
FROM charges c
JOIN appointments a ON a.appointment_id = c.appointment_id
LEFT JOIN paid p    ON p.charge_id = c.charge_id
GROUP BY a.service_line
ORDER BY billed DESC;
