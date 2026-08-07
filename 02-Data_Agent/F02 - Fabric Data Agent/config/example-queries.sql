-- =============================================================================
-- F02 · Example queries for the Fabric data agent (few-shot learning)
-- =============================================================================
-- Paste each of these into the data agent's "Example queries" pane, against the
-- lh_gold data source.
--
-- ⚠️ VALIDATE EVERY ONE. Fabric SILENTLY IGNORES example queries that fail
--    validation or don't match the selected schema. No warning, no error — the
--    example simply does nothing and you never find out. If your examples
--    "aren't working", they were probably dropped. Run each in the lh_gold SQL
--    analytics endpoint first.
--
-- Note: example queries are supported for lakehouse, warehouse and KQL sources.
-- They are NOT supported for Power BI semantic models or ontologies.
--
-- WHY THESE FIVE: each teaches a different SHAPE, not just an answer. The agent
-- generalises from the shapes to questions you never wrote.
-- =============================================================================


-- Q: Which borough generates the most revenue?
-- TEACHES: use total_amount for revenue; borough is already on the fact
SELECT pickup_borough,
       ROUND(SUM(total_amount), 2) AS revenue,
       COUNT(*) AS trips
FROM fact_trip
GROUP BY pickup_borough
ORDER BY revenue DESC;


-- Q: What is the busiest day of the week?
-- TEACHES: join dim_date; order by the NUMBER, display the NAME
SELECT d.day_of_week,
       COUNT(*) AS trips
FROM fact_trip f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.day_of_week, d.day_of_week_number
ORDER BY d.day_of_week_number;


-- Q: Do people tip more on card than cash?
-- TEACHES: tip_percentage is pre-computed; group by the decoded label
SELECT payment_type,
       COUNT(*) AS trips,
       ROUND(AVG(tip_percentage), 2) AS avg_tip_pct
FROM fact_trip
GROUP BY payment_type
ORDER BY trips DESC;


-- Q: What are the busiest pickup hours?
-- TEACHES: pickup_hour already exists; no date arithmetic required
SELECT pickup_hour,
       COUNT(*) AS trips,
       ROUND(AVG(total_amount), 2) AS avg_fare
FROM fact_trip
GROUP BY pickup_hour
ORDER BY pickup_hour;


-- Q: Which airport trips are most valuable?
-- TEACHES: use the is_airport boolean, not a brittle LIKE '%Airport%'
SELECT l.zone_name,
       COUNT(*) AS trips,
       ROUND(AVG(f.total_amount), 2) AS avg_fare
FROM fact_trip f
JOIN dim_location l ON f.pickup_location_key = l.location_key
WHERE l.is_airport = true
GROUP BY l.zone_name
ORDER BY trips DESC;


-- =============================================================================
-- OPTIONAL EXTRAS — add if you have time; more shapes means better generalisation
-- =============================================================================

-- Q: How does revenue differ between weekdays and weekends?
-- TEACHES: use the is_weekend flag rather than deriving it
SELECT d.is_weekend,
       COUNT(*) AS trips,
       ROUND(SUM(f.total_amount), 2) AS revenue,
       ROUND(AVG(f.total_amount), 2) AS avg_fare
FROM fact_trip f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.is_weekend;


-- Q: What are the most common routes between boroughs?
-- TEACHES: both pickup and dropoff borough are on the fact
SELECT pickup_borough,
       dropoff_borough,
       COUNT(*) AS trips,
       ROUND(AVG(trip_distance_miles), 2) AS avg_miles
FROM fact_trip
GROUP BY pickup_borough, dropoff_borough
ORDER BY trips DESC;


-- Q: How long do trips take on average by borough?
-- TEACHES: trip_duration_minutes is pre-computed in Silver
SELECT pickup_borough,
       ROUND(AVG(trip_duration_minutes), 1) AS avg_minutes,
       ROUND(AVG(average_speed_mph), 1) AS avg_speed_mph
FROM fact_trip
GROUP BY pickup_borough
ORDER BY avg_minutes DESC;
