# PySpark — Fabric notebook
# =============================================================================
# 03 · GOLD — curated star schema. THIS is what the data agent reads.
# =============================================================================
# THE MOST IMPORTANT DESIGN DECISION IN THIS WHOLE PROJECT
# --------------------------------------------------------
# A Fabric data agent works by generating SQL from your table and column NAMES.
# So the schema you point it at is, quite literally, its prompt.
#
#   Point it at SILVER    -> technical names (pickup_location_id, rate_code_id),
#                            row grain, no conformed dimensions. NL2SQL has to
#                            guess what things mean. Accuracy suffers.
#
#   Point it at GOLD as
#   PRE-AGGREGATED SUMMARY -> great for a dashboard, terrible for an agent. If you
#                            ship daily_revenue_by_borough, nobody can ask about
#                            tipping behaviour by hour. You have pre-decided the
#                            questions, which is the opposite of what an agent is for.
#
#   Point it at GOLD as a
#   STAR SCHEMA (this file) -> business-friendly names, full grain preserved,
#                            explicit dimension joins. Best NL2SQL accuracy AND
#                            unlimited question flexibility. This is the sweet spot.
#
# So: Gold, dimensional, at full grain. Build the summary aggregates too if you
# want dashboards — just don't point the agent at them.
#
# Attach this notebook to: lh_gold   (add lh_silver as a second lakehouse)
# =============================================================================

from pyspark.sql import functions as F

SILVER_TABLE = "lh_silver.dbo.silver_trips"   # lakehouse.schema.table
ZONES_TABLE = "lh_silver.dbo.silver_taxi_zones"

silver = spark.table(SILVER_TABLE)
print(f"silver rows: {silver.count():,}")

# =============================================================================
# DIMENSIONS
# =============================================================================

# --- dim_date ----------------------------------------------------------------
# A real date dimension so the agent never has to do date arithmetic in SQL.
# "Which day of the week is busiest?" becomes a GROUP BY, not a date function
# the model has to invent.
dim_date = (
    silver.select(F.col("pickup_date").alias("date")).distinct()
    .withColumn("date_key", F.date_format("date", "yyyyMMdd").cast("int"))
    .withColumn("year", F.year("date"))
    .withColumn("quarter", F.concat(F.lit("Q"), F.quarter("date")))
    .withColumn("month_number", F.month("date"))
    .withColumn("month_name", F.date_format("date", "MMMM"))
    .withColumn("day_of_month", F.dayofmonth("date"))
    .withColumn("day_of_week", F.date_format("date", "EEEE"))
    .withColumn("day_of_week_number", F.dayofweek("date"))
    .withColumn("week_of_year", F.weekofyear("date"))
    .withColumn("is_weekend", F.dayofweek("date").isin([1, 7]))
    .orderBy("date")
)
dim_date.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dim_date")
print(f"dim_date: {dim_date.count()} rows")

# --- dim_location ------------------------------------------------------------
# Borough is the column that carries the row-level-security story in Phase 7.
dim_location = (
    spark.table(ZONES_TABLE)
    .select(
        F.col("location_id").alias("location_key"),
        F.col("borough"),
        F.col("zone").alias("zone_name"),
        F.col("service_zone"),
    )
    .withColumn("is_airport", F.col("service_zone").isin(["Airports", "EWR"]))
    .dropDuplicates(["location_key"])
)
dim_location.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dim_location")
print(f"dim_location: {dim_location.count()} rows")

# --- dim_payment_type --------------------------------------------------------
dim_payment = (
    silver.select(F.col("payment_type")).distinct()
    .withColumn("payment_type_key", F.monotonically_increasing_id().cast("int"))
    .withColumn("is_electronic", F.col("payment_type") == "Credit card")
    .select("payment_type_key", "payment_type", "is_electronic")
)
dim_payment.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dim_payment_type")
print(f"dim_payment_type: {dim_payment.count()} rows")

# --- dim_rate_code -----------------------------------------------------------
dim_rate = (
    silver.select(F.col("rate_code")).distinct()
    .withColumn("rate_code_key", F.monotonically_increasing_id().cast("int"))
    .select("rate_code_key", "rate_code")
)
dim_rate.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dim_rate_code")
print(f"dim_rate_code: {dim_rate.count()} rows")

# =============================================================================
# FACT
# =============================================================================
# Full grain: one row per trip. Do NOT pre-aggregate here — that would decide the
# questions on the user's behalf.
#
# Note the denormalised borough/zone columns alongside the surrogate keys. Strict
# Kimball would object. But the agent generates SQL, and every join it does NOT
# have to write is a join it cannot get wrong. Denormalising the one or two
# attributes people actually filter on is a deliberate, documented trade of
# storage for accuracy.

fact_trip = (
    silver.alias("s")
    .join(dim_payment.alias("p"), F.col("s.payment_type") == F.col("p.payment_type"), "left")
    .join(dim_rate.alias("r"), F.col("s.rate_code") == F.col("r.rate_code"), "left")
    .select(
        # keys
        F.date_format(F.col("s.pickup_date"), "yyyyMMdd").cast("int").alias("date_key"),
        F.col("s.pickup_location_id").alias("pickup_location_key"),
        F.col("s.dropoff_location_id").alias("dropoff_location_key"),
        F.col("p.payment_type_key"),
        F.col("r.rate_code_key"),
        # degenerate dimensions / descriptive
        F.col("s.vendor_id"),
        F.col("s.pickup_datetime"),
        F.col("s.dropoff_datetime"),
        F.col("s.pickup_hour"),
        # denormalised for NL2SQL accuracy - see note above
        F.col("s.pickup_borough"),
        F.col("s.pickup_zone"),
        F.col("s.dropoff_borough"),
        F.col("s.dropoff_zone"),
        F.col("s.payment_type"),
        F.col("s.rate_code"),
        # measures
        F.col("s.passenger_count"),
        F.col("s.trip_distance_miles"),
        F.col("s.trip_duration_minutes"),
        F.col("s.average_speed_mph"),
        F.col("s.fare_amount"),
        F.col("s.extra_amount"),
        F.col("s.mta_tax"),
        F.col("s.improvement_surcharge"),
        F.col("s.tip_amount"),
        F.col("s.tolls_amount"),
        F.col("s.total_amount"),
        F.col("s.tip_percentage"),
    )
)

(
    fact_trip.write.mode("overwrite").option("overwriteSchema", "true")
    .format("delta").saveAsTable("fact_trip")
)
print(f"fact_trip: {spark.table('fact_trip').count():,} rows")

# =============================================================================
# OPTIONAL: aggregate tables for DASHBOARDS — not for the agent
# =============================================================================
# Build these if you want fast Power BI visuals. Do NOT add them to the data
# agent's selected tables: they invite the agent to answer from a summary when
# the user asked something the summary cannot express.

agg_daily = (
    spark.table("fact_trip").groupBy("date_key", "pickup_borough").agg(
        F.count("*").alias("trip_count"),
        F.round(F.sum("total_amount"), 2).alias("total_revenue"),
        F.round(F.avg("total_amount"), 2).alias("avg_fare"),
        F.round(F.avg("tip_percentage"), 2).alias("avg_tip_percentage"),
        F.round(F.avg("trip_distance_miles"), 2).alias("avg_distance_miles"),
    )
)
agg_daily.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("agg_daily_borough")
print(f"agg_daily_borough: {agg_daily.count():,} rows  (dashboards only)")

# =============================================================================
# VERIFY — run the questions you will ask the agent
# =============================================================================
print("\n--- gold star schema ---")
for t in ["fact_trip", "dim_date", "dim_location", "dim_payment_type", "dim_rate_code"]:
    print(f"  {t:<20} {spark.table(t).count():>10,} rows")

print("\n--- smoke test: revenue by borough ---")
display(spark.sql("""
    SELECT pickup_borough, COUNT(*) AS trips,
           ROUND(SUM(total_amount), 2) AS revenue,
           ROUND(AVG(tip_percentage), 2) AS avg_tip_pct
    FROM fact_trip
    GROUP BY pickup_borough
    ORDER BY revenue DESC
"""))

print("\n--- smoke test: busiest day of week (needs the date dimension) ---")
display(spark.sql("""
    SELECT d.day_of_week, COUNT(*) AS trips, ROUND(AVG(f.total_amount), 2) AS avg_fare
    FROM fact_trip f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.day_of_week, d.day_of_week_number
    ORDER BY d.day_of_week_number
"""))

print("\n--- smoke test: do people tip more on card? ---")
display(spark.sql("""
    SELECT payment_type, COUNT(*) AS trips, ROUND(AVG(tip_percentage), 2) AS avg_tip_pct
    FROM fact_trip
    GROUP BY payment_type
    ORDER BY trips DESC
"""))
