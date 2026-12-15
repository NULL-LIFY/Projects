import datetime as dt

from common import connect
from ingest_trips import MONTHS

con = connect()

first_year, first_month = min(MONTHS)
last_year, last_month = max(MONTHS)
START = dt.date(first_year, first_month, 1)
END = dt.date(last_year + last_month // 12, last_month % 12 + 1, 1) # exclusive

PICK, DROP =  "lpep_pickup_datetime", "lpep_dropoff_datetime"
# trips with a sane timestamp order inside the loaded months, used for percentiles
VALID = f"{DROP} > {PICK} AND {PICK} >= DATE '{START}' AND {PICK} < DATE '{END}'"

def show(title, sql):
  print(f"\n=== {title} ===")
  con.sql(sql).show(max_rows=50, max_width=250)

show("SCHEMA", "DESCRIBE bronze_green")

# one NULL count per column, read from the table so new columns are included
cols = [c for (c, *_) in con.execute("DESCRIBE bronze_green").fetchall()]
null_sql = ", ".join(f'COUNT(*) - COUNT("{c}") AS "{c}"' for c in cols)
show("NULL COUNTS PER COLUMN", f"SELECT COUNT(*) AS total_rows, {null_sql} FROM bronze_green")

show("RANGES", f"""
  SELECT MIN({PICK}) AS min_pickup, MAX({PICK}) AS max_pickup,
    MIN({DROP}) AS min_dropoff, MAX({DROP}) AS max_dropoff,
    MIN(passenger_count) AS min_pax, MAX(passenger_count) AS max_pax,
    MIN(trip_distance) AS min_dist, MAX(trip_distance) AS max_dist,
    MIN(fare_amount) AS min_fare, MAX(fare_amount) AS max_fare,
    MIN(total_amount) AS min_total, MAX(total_amount) AS max_total
  FROM bronze_green
""")

show("NON-POSISTIVE DISTANCE AND FARE", """
  SELECT COUNT(*) FILTER (WHERE trip_distance <= 0) AS nonpositive_distance,
    COUNT(*) FILTER (WHERE fare_amount <= 0) AS nonpositive_fare
  FROM bronze_green
""")

# --- BAD TIMES ---
show("BAD TIMES", f"""
  SELECT COUNT(*) FILTER (WHERE {DROP} < {PICK}) AS dropoff_before_pickup,
    COUNT(*) FILTER (WHERE {DROP} = {PICK}) AS zero_duration,
    COUNT(*) FILTER (WHERE {PICK} < DATE '{START}'
      OR {PICK} >= DATE '{END}') AS pickup_outside_period
  FROM bronze_green
""")

# --- DUPLICATES ---
show("FULL-ROW DUPLICATES", """
  SELECT (SELECT COUNT(*) FROM bronze_green)
    - (SELECT COUNT(*) FROM
        (SELECT DISTINCT * EXCLUDE (_source_file, _loaded_at) FROM bronze_green)) AS duplicate_rows
""")

# --- ZONE IDs ---
# bronze_zones.LocationID is VARCHAR, so it is cast to match the trip IDs
show("ZONE IDs NOT IN bronze_zones, AND NULLS", """
  SELECT COUNT(*) FILTER (WHERE t.PULocationID IS NULL) AS null_pu,
    COUNT(*) FILTER (WHERE t.PULocationID IS NOT NULL AND pz.LocationID IS NULL) AS unknown_pu,
    COUNT(*) FILTER (WHERE t.DOLocationID IS NULL) AS null_do,
    COUNT(*) FILTER (WHERE t.DOLocationID IS NOT NULL AND dz.LocationID IS NULL) AS unknown_do,
  FROM bronze_green t
  LEFT JOIN bronze_zones pz ON t.PULocationID = CAST(pz.LocationID AS INTEGER)
  LEFT JOIN bronze_zones dz ON t.DOLocationID = CAST(dz.LocationID AS INTEGER)  
""")

show("PAYMENT TYPES", """
  SELECT payment_type, COUNT(*) AS trips FROM bronze_green GROUP BY 1 ORDER BY 2 DESC
""")

# green only: 1 = street-hail, 2 = dispatch
show("TRIP TYPES", """
  SELECT trip_type, COUNT(*) AS trips FROM bronze_green GROUP BY 1 ORDER BY 2 DESC
""")

show("RATE CODES", """
  SELECT RatecodeID, COUNT(*) AS trips FROM bronze_green GROUP BY 1 ORDER BY 2 DESC
""")

show("STORE AND FORWARD FLAG", """
  SELECT store_and_fwd_flag, COUNT(*) AS trips FROM bronze_green GROUP BY 1 ORDER BY 2 DESC
""")

# --- NULL PASSENGERS vs PAYMENT TYPE ---
# in yellow, the NULL passenger rows were exactly payment type 0
show("NULL PASSENGERS vs PAYMENT TYPE", """
  SELECT payment_type,
    COUNT(*) FILTER(WHERE passenger_count IS NULL) AS null_passengers,
    COUNT(*) FILTER(WHERE passenger_count = 0) AS zero_passengers,
    COUNT(*) FILTER(WHERE RatecodeID IS NULL) AS null_ratecode,
    COUNT(*) FILTER(WHERE trip_type IS NULL) AS null_trip_type
  FROM bronze_green GROUP BY 1 ORDER BY 1
""")

show("NON-POSITIVE FARE AND DISTANCE BY PAYMENT TYPE","""
  SELECT payment_type,
    COUNT(*) FILTER(WHERE fare_amount <= 0) AS nonpositive_fare,
    COUNT(*) FILTER(WHERE trip_distance <= 0) AS nonpositive_distance
  FROM bronze_green GROUP BY 1 ORDER BY 1
""")

# --- PERCENTILES (valid-time rows only) ---
show("PERCENTILES (valid-time rows)",f"""
  SELECT p, distance_mi, fare, minutes
    FROM (
      SELECT UNNEST([0.5, 0.99, 0.999, 0.9999]) AS p,
        UNNEST(quantile_cont(trip_distance, [0.5, 0.99, 0.999, 0.9999])) AS distance_mi,
        UNNEST(quantile_cont(fare_amount, [0.5, 0.99, 0.999, 0.9999])) AS fare,
        UNNEST(quantile_cont(datediff('second', {PICK}, {DROP}) / 60.0, [0.5, 0.99, 0.999, 0.9999])) AS minutes
        FROM bronze_green WHERE {VALID}
    )
""")

# payment type 0 in yellow often had a positive total_amount despite fare <= 0
show("NON-POSITIVE FARE BUT POSITIVE TOTAL, BY PAYMENT TYPE", """
  SELECT payment_type,
    COUNT(*) AS nonpositive_fare,
    COUNT(*) FILTER (WHERE total_amount > 0) AS total_positive
  FROM bronze_green WHERE fare_amount <= 0 GROUP BY 1 ORDER BY 1
""")