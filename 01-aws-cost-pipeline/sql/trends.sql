-- 1. Top services by total spend
SELECT service, ROUND(SUM(cost), 2) AS total
FROM daily_costs
GROUP BY service
ORDER BY total DESC;

-- 2. Daily total with a 7-day moving average
SELECT date,
       ROUND(SUM(cost), 3) AS daily_total,
       ROUND(AVG(SUM(cost)) OVER (ORDER BY date ROWS 6 PRECEDING), 3) AS moving_avg_7d
FROM daily_costs
GROUP BY date
ORDER BY date;

-- 3. Before vs after cleanup (cleanup completed 2026-12-14)
SELECT service,
       ROUND(AVG(CASE WHEN date <  '2026-12-14' THEN cost END), 3) AS avg_daily_before,
       ROUND(AVG(CASE WHEN date >= '2026-12-14' THEN cost END), 3) AS avg_daily_after
FROM daily_costs
GROUP BY service
HAVING avg_daily_before > 0 OR avg_daily_after > 0
ORDER BY avg_daily_before DESC;
