import pathlib
import requests
import duckdb

URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
FOLDER = pathlib.Path("data/raw/zones")
FOLDER.mkdir(parents=True, exist_ok=True)
f = FOLDER / "taxi_zone_lookup.csv"
TRIPS = "data/raw/trips/yellow_tripdata_2025-01.parquet"


if not f.exists():
    print("downloading...")
    tmp = f.with_suffix(".part")
    with requests.get(URL, timeout=60) as r:
        r.raise_for_status()
        tmp.write_bytes(r.content)
    tmp.rename(f)
print("file size (KB):", round(f.stat().st_size / 1000, 1))

con = duckdb.connect()
zones = f"read_csv('{f.as_posix()}')"
trips = f"read_parquet('{TRIPS}')"

def show(title, sql):
    print(f"\n--- {title} ---")
    print(con.execute(sql).df().to_string())

show("COLUMNS AND TYPES", f"DESCRIBE SELECT * FROM {zones}")
show("ROW COUNT", f"SELECT COUNT(*) AS rows FROM {zones}")
show("FIRST 5 ROWS", f"SELECT * FROM {zones} LIMIT 5")

show("NULLS AND ID RANGE", f"""
    SELECT COUNT(*) FILTER (WHERE LocationID IS NULL) AS null_id,
           COUNT(*) FILTER (WHERE Borough IS NULL) AS null_borough,
           COUNT(*) FILTER (WHERE Zone IS NULL) AS null_zone,
           COUNT(*) FILTER (WHERE service_zone IS NULL) AS null_service_zone,
           MIN(LocationID) AS min_id, MAX(LocationID) AS max_id,
           COUNT(DISTINCT LocationID) AS distinct_ids
    FROM {zones}""")

show("ROWS PER BOROUGH", f"SELECT Borough, COUNT(*) AS zones FROM {zones} GROUP BY 1 ORDER BY 2 DESC")
show("ROWS PER SERVICE ZONE", f"SELECT service_zone, COUNT(*) AS zones FROM {zones} GROUP BY 1 ORDER BY 2 DESC")

show("ZONE NAMES USED BY MORE THAN ONE ID", f"""
    SELECT Zone, COUNT(*) AS ids, list(LocationID ORDER BY LocationID) AS location_ids
    FROM {zones} GROUP BY 1 HAVING COUNT(*) > 1 ORDER BY 1""")

show("TRIP LOCATION IDS MISSING FROM THE LOOKUP", f"""
    SELECT id, COUNT(*) AS trips FROM (
        SELECT PULocationID AS id FROM {trips}
        UNION ALL SELECT DOLocationID FROM {trips})
    WHERE id NOT IN (SELECT LocationID FROM {zones})
    GROUP BY 1 ORDER BY 2 DESC""")

show("LOOKUP ZONES NEVER USED IN THESE TRIPS", f"""
    SELECT COUNT(*) AS unused_zones FROM {zones}
    WHERE LocationID NOT IN (SELECT PULocationID FROM {trips})
      AND LocationID NOT IN (SELECT DOLocationID FROM {trips})""")