# Import necessary libraries
import pathlib
import requests
import duckdb

# Define the URL and folder path for the data
URL = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-01.parquet"
FOLDER = pathlib.Path("data/raw/trips")
FOLDER.mkdir(parents=True, exist_ok=True)
f = FOLDER / "yellow_tripdata_2025-01.parquet"

# Check if the file already exists; if not, download it
if not f.exists():
    print("downloading")
    tmp = f.with_suffix(".part")
    with requests.get(URL, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as out:
            for chunk in r.iter_content(1024 * 1024):
                out.write(chunk)
    tmp.rename(f)

# Print the size of the downloaded file in megabytes
print("file size (MB):", round(f.stat().st_size / 1_000_000, 1))

con = duckdb.connect()
path = f.as_posix()

# Execute DuckDB commands to describe the Parquet file, count the number of rows, and display the first 5 rows
print(con.execute(f"DESCRIBE SELECT * FROM read_parquet('{path}')").df().to_string())
print(con.execute(f"SELECT COUNT(*) FROM read_parquet('{path}')").fetchone()[0])
print(con.execute(f"SELECT * FROM read_parquet('{path}') LIMIT 5").df().to_string())