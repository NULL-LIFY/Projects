"""Build the silver layer for yellow taxi trips.

Reads bronze_yellow and writes two tables, both rebuilt on every run:
  silver_yellow - good rows, with standardized columns and flag columns
  silver_yellow_rejects - rows that broke a hard rule, with a reject reason

Rejected: pickup outside the loaded months, dropoff before or at pickup,
duration, distance or fare above the hard caps, and a non-positive fare on
payment types 1, 2, and 5.

Kept and flagged: payment 0, zero passengers, zero distance, a
non-positive fare on the other payment types, and values above the 99.9th
percentile. These are unusual but can be real, so analysis decides what to do.

Run from the 3_data_warehouse folder: python ingestion\\silver_yellow.py
"""

import datetime as dt

from common import connect
from ingest_trips import MONTHS

def period_bounds():
  """Return (start, end) dates covering every month in MONTHS; end is exclusive."""
  first_year, first_month = min(MONTHS)
  last_year, last_month = max(MONTHS)
  start = dt.date(first_year, first_month, 1)
  end = dt.date(last_year + last_month // 12, last_month % 12 + 1, 1)
  return start, end

# Hard caps: above these the row is treated as impossible and rejected
MAX_DURATION_MIN = 360
MAX_DISTANCE_MI = 100
MAX_FARE = 500

def build_stage_sql(period_start, period_end):
  return f"""
    CREATE OR REPLACE TEMP TABLE _yellow_stage AS
    WITH base AS (
      SELECT
        VendorID::INTEGER AS vendorid,
        tpep_pickup_datetime AS pickup_ts, -- already New York local time
        tpep_dropoff_datetime AS dropoff_ts,
        passenger_count::INTEGER AS passenger_count,
        trip_distance AS trip_distance_mi,
        RatecodeID::INTEGER AS rate_code_id,
        store_and_fwd_flag,
        PULocationID::INTEGER AS pu_zone_id,
        DOLocationID::INTEGER AS do_zone_id,
        payment_type::INTEGER AS payment_type,
        fare_amount,
        extra,
        mta_tax,
        tip_amount,
        tolls_amount,
        improvement_surcharge,
        congestion_surcharge,
        airport_fee,
        cbd_congestion_fee,
        total_amount,
        _source_file,
        datediff('second', tpep_pickup_datetime, tpep_dropoff_datetime) / 60.0 AS trip_duration_min
      FROM bronze_yellow
    )
    SELECT
      *,
      CASE 
        WHEN pickup_ts < DATE '{period_start}' OR pickup_ts >= DATE '{period_end}'
          THEN 'pickup_outside_period'
        WHEN dropoff_ts < pickup_ts THEN 'dropoff_before_pickup'
        WHEN dropoff_ts = pickup_ts THEN 'zero_duration'
        WHEN trip_duration_min > {MAX_DURATION_MIN} THEN 'duration_over_cap'
        WHEN trip_distance_mi > {MAX_DISTANCE_MI} THEN 'distance_over_cap'
        WHEN fare_amount > {MAX_FARE} THEN 'fare_over_cap'
        -- types 0, 3, and 4 can have a zero or negative fare for legitimate
        -- reasons (missing details, no charge, disputes), so they stay as flags
        WHEN fare_amount <= 0 AND payment_type IN (1, 2, 5) THEN 'non_positive_fare_type_1_2_5'
      END AS reject_reason,
      -- COALESCE turns a NULL comparison into FALSE so every flag is TRUE or FALSE
      COALESCE(payment_type = 0, FALSE) AS is_payment_type_0,
      COALESCE(passenger_count = 0, FALSE) AS is_zero_passengers,
      COALESCE(trip_distance_mi <= 0, FALSE) AS is_zero_distance,
      COALESCE(fare_amount <= 0, FALSE) AS is_nonpositive_fare
    FROM base
  """

def main():
  """Build silver_yellow and silver_yellow_rejects from bronze_yellow.

  Both tables are rebuilt completely on every run. The rules are applied once
  on a temporary table, then split into good rows and rejected rows, so every
  bronze row ends up in exactly one of the two tables.

  Arguments:
    None. The thresholds are the constants at the top of this file.

  Returns:
    None. Prints the row counts, a check that silver + rejects equals
    bronze, the number of rejects per reason, and the number of rows per
    flag in silver_yellow.
  """
  con = connect()
  start, end = period_bounds()
  con.execute(build_stage_sql(start, end))

  p_dist, p_fare, p_dur = con.execute("""
    SELECT quantile_cont(trip_distance_mi, 0.999),
      quantile_cont(fare_amount, 0.999),
      quantile_cont(trip_duration_min, 0.999)
    FROM _yellow_stage WHERE reject_reason IS NULL
  """).fetchone()
  print(f"period: {start} to {end} (exclusive)")
  print(f"p99.9 thresholds:{p_dist:.2f} mi, fare=${p_fare:.2f}, duration={p_dur:.1f} min")

  con.execute(f"""
    CREATE OR REPLACE TABLE silver_yellow AS 
    SELECT * EXCLUDE (reject_reason),
      COALESCE(trip_distance_mi > {p_dist}, FALSE) AS is_outlier_distance,
      COALESCE(fare_amount > {p_fare}, FALSE) AS is_outlier_fare,
      COALESCE(trip_duration_min > {p_dur}, FALSE) AS is_outlier_duration
    FROM _yellow_stage WHERE reject_reason IS NULL
  """)

  con.execute(f"""
    CREATE OR REPLACE TABLE silver_yellow_rejects AS
    SELECT * FROM _yellow_stage WHERE reject_reason IS NOT NULL
  """)

  bronze = con.execute("SELECT COUNT(*) FROM bronze_yellow").fetchone()[0]
  silver = con.execute("SELECT COUNT(*) FROM silver_yellow").fetchone()[0]
  rejects = con.execute("SELECT COUNT(*) FROM silver_yellow_rejects").fetchone()[0]
  print(f"bronze_yellow: {bronze:,}")
  print(f"silver_yellow: {silver:,}")
  print(f"silver_yellow_rejects: {rejects:,}")
  print(f"silver + rejects == bronze: {'OK' if silver + rejects == bronze else 'MISMATCH'}")

  print("\nrejects per reason:")
  for reason, n in con.execute("""
    SELECT reject_reason, COUNT(*) FROM silver_yellow_rejects
    GROUP BY 1 ORDER BY 2 DESC
  """).fetchall():
    print(f" {reason}: {n:,}")

  print("\nflagged rows in silver_yellow:")
  # read the flag names from the table so new flags are reported automatically
  flags = [c for (c, *_) in con.execute("DESCRIBE silver_yellow").fetchall()
           if c.startswith("is_")]
  for flag in flags:
    n = con.execute(f"SELECT COUNT(*) FROM silver_yellow WHERE {flag}").fetchone()[0]
    print(f" {flag}: {n:,}")

if __name__ == "__main__":
  main()