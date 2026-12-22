"""Profile bronze_fhv to decide the silver cleaning ruls.

Read-only. fhv has no fare, distance or payment columns, so checks are
nulls, bad timestamps, duplicates, zone IDs, SR_Flag, bases and duration.

Run from the 3_data_warehous folder: python ingestion\\profile_bronze_fhv.py
"""

import datetime as dt

from common import connect
from ingest_trips import MONTHS

con = connect()

first_year, first_month = min(MONTHS)
last_year, last_month = max(MONTHS)
START = dt.date(first_year, first_month, 1)
END = dt.date(last_year + last_month // 12, last_month % 12 + 1, 1) # exclusive

PICK, DROP = "pickup_datetime", "dropOff_datetime"
VALID = f"{DROP} > {PICK} AND {PICK} >= DATE '{START}' AND {PICK} < DATE '{END}'"

def show(title, sql):
  print(f"\n=== {title} ===")
  con.sql(sql).show(max_rows = 50, max_width = 250)


show("SCHEMA", "DESCRIBE bronze_fhv")

cols = [c for (c, *_) in con.execute("DESCRIBE bronze_fhv").fetchall()]
null_sql = ", ".join(f'COUNT(*) - COUNT("{c}") AS "{c}"' for c in cols)
show("NULL COUNTS PER COLUMN", f"SELECT COUNT(*) AS total_rows, {null_sql} FROM bronze_fhv")

show("RANGES", f"""
  SELECT MIN({PICK}) AS min_pickup, MAX({PICK}) AS max_pickup,
    MIN({DROP}) AS min_dropoff, MAX({DROP}) AS max_dropoff
  FROM bronze_fhv
""")

show("BAD TIMES", f"""
  SELECT COUNT(*) FILTER (WHERE {DROP} < {PICK}) AS dropoff_before_pickup,
    COUNT(*) FILTER (WHERE {DROP} = {PICK}) AS zero_duration,
    COUNT(*) FILTER (WHERE {PICK} < DATE '{START}' OR {PICK} >= DATE '{END}') AS pickup_outside_period,
    COUNT(*) FILTER (WHERE {DROP} IS NULL) AS null_dropoff
  FROM bronze_fhv
""")

show("FULL-ROW DUPLICATES", """
  SELECT (SELECT COUNT(*) FROM bronze_fhv)
    - (SELECT COUNT(*) FROM (
        SELECT DISTINCT * EXCLUDE (_source_file, _loaded_at) FROM bronze_fhv
        )
      ) AS duplicate_rows
""")

show("ZONE IDs NOT IN bronze_zones, AND NULLS", """
  SELECT COUNT(*) FILTER (WHERE t.PUlocationID IS NULL) AS null_pu,
    COUNT(*) FILTER (WHERE t.PUlocationID IS NOT NULL AND pz.LocationID IS NULL) unknown_pu,
    COUNT(*) FILTER (WHERE t.DOlocationID IS NULL) AS null_do,
    COUNT(*) FILTER (WHERE t.DOlocationID iS NOT NULL AND dz.LocationID IS NULL) unknown_do
  FROM bronze_fhv  AS t
  LEFT JOIN bronze_zones AS pz ON t.PUlocationID = CAST(pz.LocationID AS INTEGER)
  LEFT JOIN bronze_zones AS dz ON t.DOlocationID = CAST(dz.LocationID AS INTEGER)
""")

show("SR FLAG", "SELECT SR_Flag, COUNT(*) AS trips FROM bronze_fhv GROUP BY 1 ORDER BY 2 DESC")

show("ROWS PER FILE", "SELECT _source_file, COUNT(*) AS n FROM bronze_fhv GROUP BY 1 ORDER BY 1")

show("DURATION PERCENTILES, MINUTES (valid-time rows)", f"""
  SELECT p, minutes
  FROM (
    SELECT UNNEST([0.5, 0.99, 0.999, 0.9999]) AS p,
      UNNEST(quantile_cont(datediff('second', {PICK}, {DROP}) / 60.0,
        [0.5, 0.99, 0.999, 0.9999])) AS minutes
    FROM bronze_fhv WHERE {VALID}
  )
""")