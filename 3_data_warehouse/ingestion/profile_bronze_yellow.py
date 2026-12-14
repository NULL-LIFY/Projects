"""Profile bronze_yellow to find data quality problems before building silver.

Checks run, in order:
  1. Schema: column names and types as loaded.
  2. Nulls and ranges: nulls, zero or negative values, min/max of key columns.
  3. Bad times: dropoff before pickup, zero duration, pickups outside Jan-Mar 2025.
  4. Duplicates: fully identical rows, ignoring the audit columns.
  5. Zone IDs: null or unknown pickup/dropoff IDs against bronze_zones.
  6. Payment types: row counts, and how nulls and bad values spread across them.
  7. Percentiles: where the outlier tail starts for distance, fare and duration.
  8. Payment type 0: whether its rows carry a real total_amount.

Arguments:
  None. Run the file directly; it reads from the DuckDB file set in common.py.

Returns:
  None. Prints the results of each check.
"""
from common import connect

con = connect()

print("\nSCHEMA")
for row in con.execute("DESCRIBE bronze_yellow").fetchall():
  print(" ", row[0], row[1])

# Zero or negative distances and fares are candidates for cleaning in silver
print("\nNULLS AND RANGES")
print(con.execute("""
  SELECT
    COUNT(*) AS rows,
    COUNT(*) FILTER (WHERE passenger_count IS NULL) AS null_passengers,
    COUNT(*) FILTER (WHERE passenger_count = 0) AS zero_passengers,
    MIN(tpep_pickup_datetime) AS min_pickup,
    MAX(tpep_pickup_datetime) AS max_pickup,
    MIN(trip_distance) AS min_dist,
    MAX(trip_distance) AS max_dist,
    COUNT(*) FILTER (WHERE trip_distance <= 0) AS nonpositive_dist,
    MIN(fare_amount) AS min_fare,
    MAX(fare_amount) AS max_fare,
    COUNT(*) FILTER (WHERE fare_amount <= 0) AS nonpositive_fare,
    MIN(total_amount) AS min_total,
    MAX(total_amount) AS max_total
  FROM bronze_yellow
  """
).fetchdf().T)

# The TLC monthly files can contain stray rows from other months, hence the
# outside_jan_mar check
print("\nBAD TIMES")
print(con.execute("""
  SELECT
    COUNT(*) FILTER (WHERE tpep_dropoff_datetime < tpep_pickup_datetime) AS dropoff_before_pickup,
    COUNT(*) FILTER (WHERE tpep_dropoff_datetime = tpep_pickup_datetime) AS zero_duration,
    COUNT(*) FILTER (WHERE tpep_pickup_datetime < '2025-01-01' OR tpep_pickup_datetime >= '2025-04-01') AS outside_jan_mar
  FROM bronze_yellow
  """
).fetchdf().T)

# The audit columns are excluded because they differ between files, which
# would make otherwise identical rows look unique
print("\nDUPLICATES (full-row, ignoring audit columns)")
print(con.execute("""
  SELECT
    (SELECT COUNT(*) FROM bronze_yellow) - (SELECT COUNT(*) FROM (SELECT DISTINCT * EXCLUDE (_source_file, _loaded_at) FROM bronze_yellow)) AS duplicate_rows
""").fetchone())

# LEFT JOIN keeps unmatched trips so they can be counted. A NULL ID is a
# different problem from an ID that is missing from the lookup, so they are
# counted separately. The CAST matches the zone IDs to the trip ID type.
print("\nZONE IDs NOT IN bronze_zones and NULLS")
print(con.execute("""
  SELECT
    COUNT(*) FILTER (WHERE y.PULocationID IS NULL) AS null_pu,
    COUNT(*) FILTER (WHERE y.DOLocationID IS NULL) AS null_do,
    COUNT(*) FILTER (WHERE y.PULocationID IS NOT NULL AND pz.LocationID IS NULL) AS unknown_pu,
    COUNT(*) FILTER (WHERE y.DOLocationID IS NOT NULL AND dz.LocationID IS NULL) AS unknown_do
  FROM bronze_yellow y
  LEFT JOIN bronze_zones pz ON y.PULocationID = CAST(pz.LocationID AS INTEGER)
  LEFT JOIN bronze_zones dz ON y.DOLocationID = CAST(dz.LocationID AS INTEGER)
""").fetchdf().T)


print("\nPAYMENT TYPES")
print(con.execute("""
  SELECT payment_type, COUNT(*) FROM bronze_yellow GROUP BY 1 ORDER BY 2 DESC
""").fetchall())

# Checks whether nulls and bad values concentrate in specific payment types
# instead of being spread evenly
print("\nNULL PASSENGERS vs PAYMENT TYPE")
print(con.execute("""
  SELECT payment_type,
    COUNT(*) AS rows,
    COUNT(*) FILTER (WHERE passenger_count IS NULL) AS null_passengers,
    COUNT(*) FILTER (WHERE RatecodeID IS NULL) AS null_ratecode,
    COUNT(*) FILTER (WHERE fare_amount <= 0) AS nonpositive_fare,
    COUNT(*) FILTER (WHERE trip_distance <= 0) AS nonpositive_dist
  FROM bronze_yellow
  GROUP BY 1 
  ORDER BY 1
""").fetchdf())

# Only rows with dropoff after pickup, so negative durations don't skew the
# minutes. The 99.9% and 99.99% quantiles show where the extreme tail starts,
# which helps choose outlier cutoffs for silver.
print("\nPERCENTILES (valid-time rows only)")
print(con.execute("""
  SELECT
    quantile_cont(trip_distance, [0.5, 0.99, 0.999, 0.9999]) AS dist_q,
    quantile_cont(fare_amount, [0.5, 0.99, 0.999, 0.9999]) AS fare_q,
    quantile_cont(datediff('minute', tpep_pickup_datetime, tpep_dropoff_datetime),
      [0.5, 0.99, 0.999, 0.9999]) AS minutes_q,
  FROM bronze_yellow
  WHERE tpep_dropoff_datetime > tpep_pickup_datetime
    """).fetchdf().T)

# Payment type 0 (flex fare in the TLC data dictionary) can have a
# non-positive fare_amount; this checks whether total_amount is still usable
print("\nTYPE 0: is total_amount positive when fare_amount isn't?")
print(con.execute("""
  SELECT COUNT(*) AS rows,
    COUNT(*) FILTER (WHERE total_amount > 0) AS positive_total
  FROM bronze_yellow
  WHERE payment_type = 0 AND fare_amount <= 0
    """).fetchone())