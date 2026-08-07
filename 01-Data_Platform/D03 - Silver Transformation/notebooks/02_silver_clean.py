# PySpark — Fabric notebook
# =============================================================================
# 02 · SILVER — cleaned, conformed, deduplicated
# =============================================================================
# SILVER RULE: fix errors, standardise formats, remove duplicates, enrich with
# reference data. Still row-grain — one row per trip. Still fairly technical
# column names. This is the layer analysts and data scientists work from.
#
# Every filter below is a documented BUSINESS RULE, and we count what each one
# removes. "We dropped 3.1% of rows, here is the breakdown" is defensible;
# "we cleaned the data" is not.
#
# Attach this notebook to: lh_silver   (add lh_bronze as a second lakehouse)
# =============================================================================

from pyspark.sql import functions as F
from pyspark.sql.window import Window

BRONZE_TABLE = "lh_bronze.bronze_yellow_taxi"   # adjust if your names differ
SILVER_TABLE = "silver_trips"
ZONE_TABLE = "silver_taxi_zones"

bronze = spark.table(BRONZE_TABLE)
start_count = bronze.count()
print(f"bronze rows: {start_count:,}")

# -----------------------------------------------------------------------------
# 1. Reference data: taxi zone lookup (LocationID -> Borough, Zone)
# -----------------------------------------------------------------------------
# Without this, puLocationId is an opaque integer and the data agent can only
# answer "revenue from zone 237?" — which nobody asks. The borough column is
# ALSO what makes a believable row-level-security story in Phase 7.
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
    print(f"zone lookup loaded from source: {zones.count()} zones")
except Exception as e:
    # Fail loudly but stay runnable — a hackathon should not stop because a
    # third-party CDN moved a CSV.
    print(f"! could not fetch zone lookup ({type(e).__name__}: {e})")
    print("  falling back to a minimal borough map; some boroughs will be 'Unknown'.")
    fallback = [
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
    ]
    zones = spark.createDataFrame(fallback, ["location_id", "borough", "zone", "service_zone"])

zones.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable(ZONE_TABLE)

# -----------------------------------------------------------------------------
# 2. Type casting and consistent snake_case naming
# -----------------------------------------------------------------------------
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

# -----------------------------------------------------------------------------
# 3. Data quality rules — each counted, so the losses are defensible
# -----------------------------------------------------------------------------
rules = {
    "null_key_timestamps": F.col("pickup_datetime").isNull() | F.col("dropoff_datetime").isNull(),
    "dropoff_before_pickup": F.col("dropoff_datetime") <= F.col("pickup_datetime"),
    "trip_over_24h": F.unix_timestamp("dropoff_datetime") - F.unix_timestamp("pickup_datetime") > 86400,
    "non_positive_fare": F.col("fare_amount") <= 0,
    "non_positive_total": F.col("total_amount") <= 0,
    "implausible_total": F.col("total_amount") > 1000,
    "zero_or_negative_distance": F.col("trip_distance_miles") <= 0,
    "implausible_distance": F.col("trip_distance_miles") > 200,
    "bad_passenger_count": (F.col("passenger_count") < 1) | (F.col("passenger_count") > 9),
}

print("\n--- data quality rejections ---")
rejected = None
for name, condition in rules.items():
    n = typed.filter(condition).count()
    print(f"  {name:<28} {n:>9,}  ({100 * n / start_count:.2f}%)")
    rejected = condition if rejected is None else (rejected | condition)

clean = typed.filter(~rejected)
after_rules = clean.count()
print(f"\n  rows after rules: {after_rules:,}  (removed {start_count - after_rules:,})")

# -----------------------------------------------------------------------------
# 4. Deduplication
# -----------------------------------------------------------------------------
# Same vendor, same pickup/dropoff time, same locations, same fare = duplicate.
# Order by ingestion time so reruns are deterministic.
dedup_key = ["vendor_id", "pickup_datetime", "dropoff_datetime",
             "pickup_location_id", "dropoff_location_id", "total_amount"]
w = Window.partitionBy(*dedup_key).orderBy(F.col("_ingested_at").asc())
deduped = (
    clean.withColumn("_rn", F.row_number().over(w))
         .filter(F.col("_rn") == 1)
         .drop("_rn")
)
after_dedup = deduped.count()
print(f"  duplicates removed: {after_rules - after_dedup:,}")

# -----------------------------------------------------------------------------
# 5. Enrich: decode codes, derive measures, attach zones
# -----------------------------------------------------------------------------
payment_map = F.create_map([F.lit(x) for kv in {
    "1": "Credit card", "2": "Cash", "3": "No charge",
    "4": "Dispute", "5": "Unknown", "6": "Voided trip",
    "CRD": "Credit card", "CSH": "Cash", "NOC": "No charge",
    "DIS": "Dispute", "UNK": "Unknown",
}.items() for x in kv])

rate_map = F.create_map([F.lit(x) for kv in {
    1: "Standard rate", 2: "JFK", 3: "Newark",
    4: "Nassau or Westchester", 5: "Negotiated fare", 6: "Group ride",
}.items() for x in kv])

pu = zones.select(
    F.col("location_id").alias("pickup_location_id"),
    F.col("borough").alias("pickup_borough"),
    F.col("zone").alias("pickup_zone"),
)
do = zones.select(
    F.col("location_id").alias("dropoff_location_id"),
    F.col("borough").alias("dropoff_borough"),
    F.col("zone").alias("dropoff_zone"),
)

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

(
    silver.write.mode("overwrite").option("overwriteSchema", "true")
    .format("delta").saveAsTable(SILVER_TABLE)
)

# -----------------------------------------------------------------------------
# 6. Verify
# -----------------------------------------------------------------------------
result = spark.table(SILVER_TABLE)
final_count = result.count()
print("\n--- silver complete ---")
print(f"  bronze -> silver : {start_count:,} -> {final_count:,}  ({100 * final_count / start_count:.1f}% retained)")
result.printSchema()
display(result.limit(10))

print("\n--- sanity: trips by pickup borough ---")
display(
    result.groupBy("pickup_borough").agg(
        F.count("*").alias("trips"),
        F.round(F.avg("total_amount"), 2).alias("avg_total"),
    ).orderBy(F.desc("trips"))
)
