"""Export the gold summary tables to Parquet files for Power BI.

Run from the 3_data_warehouse folder, after the pipeline has finished:
  python dashboard\\export_gold.py

Arguments:
    None.

Returns:
    None. Writes one Parquet file per table into data/export and prints
    the name of each exported table.
"""

from pathlib import Path  # handles folder and file locations

import duckdb  # reads the warehouse database

# This file is in 3_data_warehouse/dashboard, so two levels up is the main folder
ROOT = Path(__file__).resolve().parent.parent

# Folder that will hold the files Power BI reads
OUT = ROOT / "data" / "export"
# Create it if needed, without an error if it already exists
OUT.mkdir(parents=True, exist_ok=True)

# Read-only, so this script cannot change the warehouse by accident
con = duckdb.connect(str(ROOT / "taxi.duckdb"), read_only=True)

# Only the small summary tables; fact_trips is too large for the dashboard
for table in ["agg_daily_trips", "agg_hourly_trips_weather"]:
    # as_posix() writes the path with forward slashes, which is safe inside SQL
    path = (OUT / f"{table}.parquet").as_posix()
    # COPY writes the whole table to a file, replacing the previous export
    con.execute(f"COPY gold.{table} TO '{path}' (FORMAT parquet)")
    print("exported", table)

# Release the database file so Dagster and dbt can use it again
con.close()