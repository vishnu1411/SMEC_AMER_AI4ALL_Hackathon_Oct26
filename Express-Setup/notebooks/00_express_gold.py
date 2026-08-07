# PySpark — Fabric notebook
# =============================================================================
# EXPRESS SETUP — Bronze -> Silver -> Gold in a single run
# =============================================================================
# Use this if you want to start at F01 (the Fabric data agent) and skip Track 1.
#
# It produces the EXACT SAME Gold schema as D01-D04, so F01's instructions and
# example queries work unchanged. Same table names, same column names, same
# semantics. Nothing downstream knows the difference.
#
# What it does differently from the full track:
#   • one lakehouse instead of three (writes only Gold)
#   • a smaller slice of days, so it finishes in minutes rather than an hour
#   • no intermediate Bronze/Silver tables persisted (set PERSIST_LAYERS = True
#     if you want them for inspection)
#
# What it does NOT do: teach you anything. The reasoning behind every rule here
# is in D02-D04. This is the fast path, not the short version.
#
# SETUP
#   1. Create a workspace on a paid F2+ capacity
#   2. Create ONE lakehouse named  lh_gold
#   3. Create a notebook, attach it to lh_gold, paste this file, Run all
#
# RUNTIME  roughly 5-10 minutes on F2 with the default 7-day slice.
# =============================================================================

from pyspark.sql import functions as F
from pyspark.sql.window import Window

# --- configuration -----------------------------------------------------------
YEAR = 2018
MONTH = 6
DAYS = 7                # 7 days ~ 2M trips. Set to 31 for the full month (~9M).
PERSIST_LAYERS = False  # True also writes bronze_yellow_taxi and silver_trips

WASBS = "wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow"

print("=" * 70)
print("EXPRESS SETUP - building the Gold layer")
print(f"  source : {WASBS}")
print(f"  slice  : {YEAR}-{MONTH:02d}, first {DAYS} day(s)")
print("  target : lh_gold  (fact_trip + 4 dimensions)")
print("=" * 70)

# =============================================================================
# BRONZE - raw read (see D02 for why lineage columns matter)
# =============================================================================
print("\n[1/4] reading source ...")

bronze = (
    spark.read.parquet(WASBS)
    .filter((F.col("puYear") == YEAR) & (F.col("puMonth") == MONTH))
    .withColumn("_ingested_at", F.current_timestamp())
    .withColumn("_source", F.lit(WASBS))
    .withColumn("_source_slice", F.lit(f"puYear={YEAR}, puMonth={MONTH}, first {DAYS} days"))
)

# Trim to the day window early - this is what keeps the run to minutes.
bronze = bronze.filter(F.dayofmonth("tpepPickupDateTime") <= DAYS)

if PERSIST_LAYERS:
    bronze.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("bronze_yellow_taxi")
    bronze = spark.table("bronze_yellow_taxi")
else:
    bronze.cache()

raw_count = bronze.count()
print(f"      {raw_count:,} raw rows")

# =============================================================================
# SILVER - clean, dedupe, enrich (see D03 for the reasoning behind each rule)
# =============================================================================
print("\n[2/4] cleaning ...")

# Taxi zone lookup: turns puLocationId into a borough, which is what makes the
# row-level security demo in A02 possible at all.
ZONE_CSV = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
try:
    import pandas as pd

    zones_pd = pd.read_csv(ZONE_CSV)
    zones_pd.columns = [c.strip().lower() for c in zones_pd.columns]
    zones = spark.createDataFrame(zones_pd).select(
        F.col("locationid").cast("int").alias("location_id"),
        F.initcap(F.trim("borough")).alias("borough"),
        F.trim("zone").alias("zone"),
        F.trim("service_zone").alias("service_zone"),
    )
    print(f"      zone lookup: {zones.count()} zones")
except Exception as e:
    print(f"      ! zone lookup unavailable ({type(e).__name__}); using fallback map")
    zones = spark.createDataFrame(
        [
            (1, "EWR", "Newark Airport", "EWR"), (132, "Queens", "JFK Airport", "Airports"),
            (138, "Queens", "LaGuardia Airport", "Airports"), (161, "Manhattan", "Midtown Center", "Yellow Zone"),
            (162, "Manhattan", "Midtown East", "Yellow Zone"), (163, "Manhattan", "Midtown North", "Yellow Zone"),
            (170, "Manhattan", "Murray Hill", "Yellow Zone"), (186, "Manhattan", "Penn Station", "Yellow Zone"),
            (230, "Manhattan", "Times Sq", "Yellow Zone"), (236, "Manhattan", "Upper East Side N", "Yellow Zone"),
            (237, "Manhattan", "Upper East Side S", "Yellow Zone"), (238, "Manhattan", "Upper West Side N", "Yellow Zone"),
            (239, "Manhattan", "Upper West Side S", "Yellow Zone"), (142, "Manhattan", "Lincoln Square East", "Yellow Zone"),
            (48, "Manhattan", "Clinton East", "Yellow Zone"), (68, "Manhattan", "East Chelsea", "Yellow Zone"),
            (79, "Manhattan", "East Village", "Yellow Zone"), (107, "Manhattan", "Gramercy", "Yellow Zone"),
            (7, "Queens", "Astoria", "Boro Zone"), (33, "Brooklyn", "Brooklyn Heights", "Boro Zone"),
            (61, "Brooklyn", "Crown Heights North", "Boro Zone"), (76, "Brooklyn", "East New York", "Boro Zone"),
            (3, "Bronx", "Allerton/Pelham Gardens", "Boro Zone"), (18, "Bronx", "Bedford Park", "Boro Zone"),
            (23, "Staten Island", "Bloomfield/Emerson Hill", "Boro Zone"),
        ],
        ["location_id", "borough", "zone", "service_zone"],
    )

typed = bronze.select(
    F.col("vendorID").cast("string").alias("vendor_id"),
    F.col("tpepPickupDateTime").cast("timestamp").alias("pickup_datetime"),
    F.col("tpepDropoffDateTime").cast("timestamp").alias("dropoff_datetime"),
    F.col("passengerCount").cast("int").alias("passenger_count"),
    F.col("tripDistance").cast("double").alias("trip_distance_miles"),
    F.col("puLocationId").cast("int").alias("pickup_location_id"),
    F.col("doLocationId").cast("int").alias("dropoff_location_id"),
    F.col("rateCodeId").cast("int").alias("rate_code_id"),
    F.col("paymentType").cast("string").alias("payment_type_raw"),
    F.col("fareAmount").cast("double").alias("fare_amount"),
    F.col("extra").cast("double").alias("extra_amount"),
    F.col("mtaTax").cast("double").alias("mta_tax"),
    F.col("improvementSurcharge").cast("double").alias("improvement_surcharge"),
    F.col("tipAmount").cast("double").alias("tip_amount"),
    F.col("tollsAmount").cast("double").alias("tolls_amount"),
    F.col("totalAmount").cast("double").alias("total_amount"),
    F.col("_ingested_at"),
)

# The same nine rules as D03. Counted individually there; applied in one pass
# here for speed. If you care WHY each exists, that is exactly what D03 covers.
clean = typed.filter(
    ~(
        F.col("pickup_datetime").isNull()
        | F.col("dropoff_datetime").isNull()
        | (F.col("dropoff_datetime") <= F.col("pickup_datetime"))
        | ((F.unix_timestamp("dropoff_datetime") - F.unix_timestamp("pickup_datetime")) > 86400)
        | (F.col("fare_amount") <= 0)
        | (F.col("total_amount") <= 0)
        | (F.col("total_amount") > 1000)
        | (F.col("trip_distance_miles") <= 0)
        | (F.col("trip_distance_miles") > 200)
        | (F.col("passenger_count") < 1)
        | (F.col("passenger_count") > 9)
    )
)

dedup_key = ["vendor_id", "pickup_datetime", "dropoff_datetime",
             "pickup_location_id", "dropoff_location_id", "total_amount"]
w = Window.partitionBy(*dedup_key).orderBy(F.col("_ingested_at").asc())
deduped = clean.withColumn("_rn", F.row_number().over(w)).filter(F.col("_rn") == 1).drop("_rn")

payment_map = F.create_map([F.lit(x) for kv in {
    "1": "Credit card", "2": "Cash", "3": "No charge", "4": "Dispute",
    "5": "Unknown", "6": "Voided trip",
    "CRD": "Credit card", "CSH": "Cash", "NOC": "No charge", "DIS": "Dispute", "UNK": "Unknown",
}.items() for x in kv])

rate_map = F.create_map([F.lit(x) for kv in {
    1: "Standard rate", 2: "JFK", 3: "Newark",
    4: "Nassau or Westchester", 5: "Negotiated fare", 6: "Group ride",
}.items() for x in kv])

pu = zones.select(F.col("location_id").alias("pickup_location_id"),
                  F.col("borough").alias("pickup_borough"), F.col("zone").alias("pickup_zone"))
do = zones.select(F.col("location_id").alias("dropoff_location_id"),
                  F.col("borough").alias("dropoff_borough"), F.col("zone").alias("dropoff_zone"))

silver = (
    deduped
    .withColumn("trip_duration_minutes",
                F.round((F.unix_timestamp("dropoff_datetime") - F.unix_timestamp("pickup_datetime")) / 60.0, 2))
    .withColumn("payment_type", F.coalesce(payment_map[F.col("payment_type_raw")], F.lit("Unknown")))
    .withColumn("rate_code", F.coalesce(rate_map[F.col("rate_code_id")], F.lit("Unknown")))
    .withColumn("tip_percentage",
                F.when(F.col("fare_amount") > 0,
                       F.round(100 * F.col("tip_amount") / F.col("fare_amount"), 2)).otherwise(F.lit(0.0)))
    .withColumn("average_speed_mph",
                F.when(F.col("trip_duration_minutes") > 0,
                       F.round(F.col("trip_distance_miles") / (F.col("trip_duration_minutes") / 60.0), 2)).otherwise(None))
    .withColumn("pickup_date", F.to_date("pickup_datetime"))
    .withColumn("pickup_hour", F.hour("pickup_datetime"))
    .join(F.broadcast(pu), "pickup_location_id", "left")
    .join(F.broadcast(do), "dropoff_location_id", "left")
    .withColumn("pickup_borough", F.coalesce("pickup_borough", F.lit("Unknown")))
    .withColumn("dropoff_borough", F.coalesce("dropoff_borough", F.lit("Unknown")))
    .drop("payment_type_raw")
)

if PERSIST_LAYERS:
    zones.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("silver_taxi_zones")
    silver.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("silver_trips")
    silver = spark.table("silver_trips")
else:
    silver.cache()

clean_count = silver.count()
print(f"      {clean_count:,} clean rows  ({100 * clean_count / raw_count:.1f}% retained)")

# =============================================================================
# GOLD - star schema (see D04 for why this shape, at full grain)
# =============================================================================
print("\n[3/4] building the star schema ...")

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
)
dim_date.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dim_date")

dim_location = (
    zones.select(
        F.col("location_id").alias("location_key"),
        F.col("borough"),
        F.col("zone").alias("zone_name"),
        F.col("service_zone"),
    )
    .withColumn("is_airport", F.col("service_zone").isin(["Airports", "EWR"]))
    .dropDuplicates(["location_key"])
)
dim_location.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dim_location")

dim_payment = (
    silver.select("payment_type").distinct()
    .withColumn("payment_type_key", F.monotonically_increasing_id().cast("int"))
    .withColumn("is_electronic", F.col("payment_type") == "Credit card")
    .select("payment_type_key", "payment_type", "is_electronic")
)
dim_payment.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dim_payment_type")

dim_rate = (
    silver.select("rate_code").distinct()
    .withColumn("rate_code_key", F.monotonically_increasing_id().cast("int"))
    .select("rate_code_key", "rate_code")
)
dim_rate.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("dim_rate_code")

fact_trip = (
    silver.alias("s")
    .join(dim_payment.alias("p"), F.col("s.payment_type") == F.col("p.payment_type"), "left")
    .join(dim_rate.alias("r"), F.col("s.rate_code") == F.col("r.rate_code"), "left")
    .select(
        F.date_format(F.col("s.pickup_date"), "yyyyMMdd").cast("int").alias("date_key"),
        F.col("s.pickup_location_id").alias("pickup_location_key"),
        F.col("s.dropoff_location_id").alias("dropoff_location_key"),
        F.col("p.payment_type_key"),
        F.col("r.rate_code_key"),
        F.col("s.vendor_id"),
        F.col("s.pickup_datetime"),
        F.col("s.dropoff_datetime"),
        F.col("s.pickup_hour"),
        F.col("s.pickup_borough"),
        F.col("s.pickup_zone"),
        F.col("s.dropoff_borough"),
        F.col("s.dropoff_zone"),
        F.col("s.payment_type"),
        F.col("s.rate_code"),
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
fact_trip.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable("fact_trip")

# =============================================================================
# VERIFY - the same smoke tests as D04
# =============================================================================
print("\n[4/4] verifying ...\n")

for t in ["fact_trip", "dim_date", "dim_location", "dim_payment_type", "dim_rate_code"]:
    print(f"  {t:<20} {spark.table(t).count():>10,} rows")

print("\n  revenue by borough:")
display(spark.sql("""
    SELECT pickup_borough, COUNT(*) AS trips,
           ROUND(SUM(total_amount), 2) AS revenue,
           ROUND(AVG(tip_percentage), 2) AS avg_tip_pct
    FROM fact_trip
    GROUP BY pickup_borough
    ORDER BY revenue DESC
"""))

print("  busiest day of week (proves the date dimension joins):")
display(spark.sql("""
    SELECT d.day_of_week, COUNT(*) AS trips, ROUND(AVG(f.total_amount), 2) AS avg_fare
    FROM fact_trip f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.day_of_week, d.day_of_week_number
    ORDER BY d.day_of_week_number
"""))

print("  tipping by payment type:")
display(spark.sql("""
    SELECT payment_type, COUNT(*) AS trips, ROUND(AVG(tip_percentage), 2) AS avg_tip_pct
    FROM fact_trip GROUP BY payment_type ORDER BY trips DESC
"""))

# The actual date range, so you can put a true statement in the F01 instructions.
rng = spark.sql("SELECT MIN(pickup_datetime) AS a, MAX(pickup_datetime) AS b FROM fact_trip").collect()[0]

print("\n" + "=" * 70)
print("  DONE. lh_gold now holds the same star schema D01-D04 produces.")
print()
print(f"  Your data covers:  {rng['a']}  ->  {rng['b']}")
print("  Use THAT range in the F01 data agent instructions, not 'June 2018',")
print("  or the agent will misreport the period it can answer for.")
print()
print("  Next:  02-Data_Agent/F01 - Fabric Data Agent/01-challenge.md")
print("=" * 70)
