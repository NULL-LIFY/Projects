"""Profile bronze_fhvhv to decide the silver cleaning rules.

Read-only. About 60 million rows, so percentiles are approximate and the
duplicate check uses key columns instead of every column.

Run from the 3_data_warehouse folder: python ingestion\\profile_bronze_fhvhv.py
"""

import datetime as dt

from common import connect
from ingest_trips import MONTHS

con = connect()

first_year, first_month = min(MONTHS)
last_year, last_month = max(MONTHS)
START = dt.date(first_year, first_month, 1)
END = dt.date(last_year + last_month // 12, last_month % 12 + 1, 1) # exclusive

PICK, DROP = "pickup_datetime", "dropoff_datetime"
VALID = f"{DROP} > {PICK} AND {PICK} >= DATE '{START}' AND {PICK} < DATE '{END}'"

def show(title, sql):
  print(f"\n=== {title} ===")
  con.sql(sql).show(max_rows= 50, max_width=250)


show("SCHEMA", "DESCRIBE bronze_fhvhv")

cols = [c for (c, *_) in con.execute("DESCRIBE bronze_fhvhv").fetchall()]
null_sql = ", ".join(f'COUNT(*) - COUNT("{c}") AS "{c}"' for c in cols)
show("NULL COUNTS PER COLUMN", f"SELECT COUNT(*) AS total_rows, {null_sql} FROM bronze_fhvhv")

show("RANGES", f"""
  SELECT MIN({PICK}) AS min_pickup, MAX({PICK}) AS max_pickup,
    MIN(trip_miles) AS min_miles, MAX(trip_miles) AS max_miles,
    MIN(trip_time) AS min_time_s, MAX(trip_time) AS max_trip_s,
    MIN(base_passenger_fare) AS min_fare, MAX(base_passenger_fare) AS max_fare,
    MIN(driver_pay) AS min_pay, MAX(driver_pay) AS max_pay,
    MIN(tips) AS min_tips, MAX(tips) AS max_tips
  FROM bronze_fhvhv
""")

show("NON-POSITIVE DISTANCE, TIME, FARE, PAY", """
  SELECT COUNT(*) FILTER (WHERE trip_miles <= 0) AS nonpositive_miles,
    COUNT(*) FILTER (WHERE trip_time <= 0) AS nonpositive_time,
    COUNT(*) FILTER (WHERE base_passenger_fare <= 0) AS nonpositive_fare,
    COUNT(*) FILTER (WHERE driver_pay <= 0) AS nonpositive_pay,
    COUNT(*) FILTER (WHERE tips < 0) AS negative_tips
  FROM bronze_fhvhv
""")

# trip_time is in seconds; compare with the pickup and dropoff timestamps
show("TRIP TIME vs TIMESTAMP DURATION (valid-time rows)", f"""
  SELECT COUNT(*) FILTER (WHERE abs(trip_time - datediff('second', {PICK}, {DROP}))) AS differs_by_over_60s,
    COUNT(*) AS rows_checked
  FROM bronze_fhvhv
  WHERE {VALID}
""")

show("DUPLICATES ON KEY COLUMNS", f"""
  SELECT COUNT(*) - COUNT(DISTINCT (hvfhs_license_num, request_datetime, {PICK}, {DROP},
    PULocationID, DOLocationID, trip_miles, driver_pay)) AS duplicate_rows
  FROM bronze_fhvhv
""")

show("ZONE IDs NOT IN bronze_zones, AND NULLS", """
  SELECT COUNT(*) FILTER (WHERE t.PULocationID IS NULL) AS null_pu,
    COUNT(*) FILTER (WHERE t.PULocationID IS NOT NULL AND pz.LocationID IS NULL) AS unknown_pu,
    COUNT(*) FILTER (WHERE t.DOLocationID IS NULL) AS null_do,
    COUNT(*) FILTER (WHERE t.DOLocationID IS NOT NULL AND dz.LocationID IS NULL) AS unknown_do
  FROM bronze_fhvhv AS t
  LEFT JOIN bronze_zones AS pz ON t.PULocationID = CAST(pz.LocationID AS INTEGER)
  LEFT JOIN bronze_zones AS dz ON t.DOLocationID = CASt(dz.LocationID AS INTEGER)
""")

show("LICENSES (companies)", """
  SELECT hvfhs_license_num, COUNT(*) AS trips
  FROM bronze_fhvhv GROUP BY 1 ORDER BY 2 DESC
""")

for flag in ("shared_request_flag", "shared_match_flag", "access_a_ride_flag", "wav_request_flag", "wav_match_flag"):
  show(flag.upper(), f"SELECT {flag}, COUNT(*) AS trips FROM bronze_fhvhv GROUP BY 1 ORDER BY 2 DESC")

show("ROWS PER FILE", "SELECT _source_file, COUNT(*) AS n FROM bronze_fhvhv GROUP BY 1 ORDER BY 2 DESC")

show("PERCENTILES (valid-time rows, approximate)", f"""
  SELECT p, miles, fare, driver_pay, minutes
  FROM (
    SELECT UNNEST([0.5, 0.99, 0.999, 0.999]) AS p,
      UNNEST(approx_quantile(trip_miles, [0.5, 0.99, 0.999, 0.9999])) AS miles,
      UNNEST(approx_quantile(base_passenger_fare, [0.5, 0.99, 0.999, 0.9999])) AS fare,
      UNNEST(approx_quantile(driver_pay, [0.5, 0.99, 0.999, 0.9999])) AS driver_pay,
      UNNEST(approx_quantile(datediff('second', {PICK}, {DROP}) / 60.0,
        [0.5, 0.99, 0.999, 0.9999])) AS minutes
    FROM bronze_fhvhv WHERE {VALID}
  )
""")