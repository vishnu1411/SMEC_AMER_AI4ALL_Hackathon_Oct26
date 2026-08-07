# PySpark — Fabric notebook
# =============================================================================
# 01 · BRONZE — raw ingestion, no transformation
# =============================================================================
# Source : NYC TLC Yellow Taxi (Azure Open Datasets), public, no credentials
#          wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
#          Partitioned by puYear=YYYY/puMonth=M. ~1.5B rows (50 GB) in total —
#          we take a slice, because an F2 capacity is 2 CUs, not a cluster.
#
# BRONZE RULE: store it exactly as it arrives. No cleaning, no renaming, no
# dropping of bad rows. Bronze is your source of truth and your replay buffer.
# The one thing we DO change is the row subset, and only because of capacity —
# so we record that decision IN the table rather than leaving it a mystery.
#
# Attach this notebook to: lh_bronze
# =============================================================================

from pyspark.sql import functions as F

# --- configuration -----------------------------------------------------------
YEARS = [2018]
MONTHS = [6]            # one month is ~9M rows. Add months once it runs clean.
BRONZE_TABLE = "bronze_yellow_taxi"

BLOB_ACCOUNT = "azureopendatastorage"
BLOB_CONTAINER = "nyctlc"
BLOB_PATH = "yellow"
WASBS = f"wasbs://{BLOB_CONTAINER}@{BLOB_ACCOUNT}.blob.core.windows.net/{BLOB_PATH}"

print(f"source: {WASBS}")
print(f"slice : years={YEARS} months={MONTHS}")

# --- read --------------------------------------------------------------------
# Partition pruning: filtering on puYear/puMonth means Spark only opens those
# folders. Without it you will pull 50 GB and stall the capacity.
df = spark.read.parquet(WASBS).filter(
    F.col("puYear").isin(YEARS) & F.col("puMonth").isin(MONTHS)
)

# --- lineage columns ---------------------------------------------------------
# The only additions Bronze permits: where it came from and when we took it.
# Without these, "why does this table have 9M rows?" is unanswerable in a month.
bronze = (
    df.withColumn("_ingested_at", F.current_timestamp())
      .withColumn("_source", F.lit(WASBS))
      .withColumn("_source_slice", F.lit(f"puYear in {YEARS}, puMonth in {MONTHS}"))
)

# --- write -------------------------------------------------------------------
(
    bronze.write
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .format("delta")
    .saveAsTable(BRONZE_TABLE)
)

# --- verify ------------------------------------------------------------------
result = spark.table(BRONZE_TABLE)
print(f"\nrows written : {result.count():,}")
print(f"columns      : {len(result.columns)}")
result.printSchema()
display(result.limit(5))

# Profile the raw data BEFORE cleaning it. These counts justify every rule you
# are about to write in Silver — and they make a good slide.
print("\n--- raw data quality (this is WHY silver exists) ---")
display(
    result.select(
        F.count("*").alias("total_rows"),
        F.sum(F.when(F.col("fareAmount") <= 0, 1).otherwise(0)).alias("non_positive_fare"),
        F.sum(F.when(F.col("tripDistance") <= 0, 1).otherwise(0)).alias("zero_distance"),
        F.sum(F.when(F.col("passengerCount") == 0, 1).otherwise(0)).alias("zero_passengers"),
        F.sum(F.when(F.col("tpepDropoffDateTime") < F.col("tpepPickupDateTime"), 1).otherwise(0)).alias("dropoff_before_pickup"),
        F.sum(F.when(F.col("totalAmount") > 500, 1).otherwise(0)).alias("implausible_total"),
    )
)
