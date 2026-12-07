import datetime as dt
import pathlib

import duckdb
import requests

BASE = "https://d37ci6vzurychx.cloudfront.net/trip-data"
MONTH = "2025-01"   # which month to inspect

# the 3_data_warehouse folder is one level above this file's folder (ingestion)
FOLDER = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw" / "trips"

# checks shared by yellow and green, as (label to print, SQL condition that is true for a bad row)
FARE_CHECKS = [
  ("distance is zero or negative", "trip_distance <= 0"),
  ("passenger count null or 0", "passenger_count IS NULL OR passenger_count <= 0"),
  ("fare amount is negative", "fare_amount < 0"),
  ("total is zero or negative", "total_amount <= 0"),
]

TYPES = {
  "yellow": {
    "pickup": "tpep_pickup_datetime",
    "dropoff": "tpep_dropoff_datetime",
    "extra": FARE_CHECKS,
  },
  "green": {
    "pickup": "lpep_pickup_datetime",
    "dropoff": "lpep_dropoff_datetime",
    "extra": FARE_CHECKS,
  },
  "fhv": {
    "pickup": "pickup_datetime",
    "dropoff": "dropoff_datetime",
    "extra": [],
  },
  "fhvhv": {  # big file (~20M rows): comment this block out for quick runs
    "pickup": "pickup_datetime",
    "dropoff": "dropoff_datetime",
    "extra": [
      ("miles is zero or negative", "trip_miles <= 0"),
      ("passenger fare is negative", "base_passenger_fare < 0"),
      ("driver pay is negative", "driver_pay < 0"),
    ],
  },
}

def download(url, dest, timeout=120):
    """Download a URL to a local file, but only if that file isn't there yet.

    The data is first written to a temporary ".part" file and renamed at the
    end, so an interrupted download never leaves a half-finished file under
    the real name.

    Arguments:
        url (str): The web address to download from.
        dest (Path): Where to save the file. Missing parent folders are
            created automatically. If the file already exists, nothing is
            downloaded.
        timeout (int, optional): Seconds to wait for the server before giving
            up. Default is 120.

    Returns:
        bool: True if a new file was downloaded, False if it already existed.

    Raises:
        requests.HTTPError: If the server answers with an error status.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return False
    tmp = dest.with_suffix(".part")
    with requests.get(url, stream=True, timeout=timeout) as r:
        if not r.ok:
            print(r.status_code, r.text[:500])
        r.raise_for_status()
        with open(tmp, "wb") as out:
            for chunk in r.iter_content(1024 * 1024):
                out.write(chunk)
    tmp.rename(dest) # only a complete download gets the real name
    return True

def inspect(taxi, cfg):
    """Download one taxi type's file for MONTH and print its structure and problems.

    Arguments:
        taxi (str): Taxi type as it appears in the file name:
            "yellow", "green", "fhv", or "fhvhv".
        cfg (dict): Settings for that type, taken from TYPES:
            "pickup" / "dropoff" are the timestamp column names, and
            "extra" is a list of (label, SQL condition) checks specific to the type.

    Returns:
        None. Prints the file size, columns and types, first 5 rows, row count,
        a table of problem counts, and the number of fully duplicated rows.
    """
    name = f"{taxi}_tripdata_{MONTH}.parquet"
    f = FOLDER / name
    got = download(f"{BASE}/{name}", f)
    print(f"\n{'=' * 60}\n{taxi.upper()} {name} ({'downloaded' if got else 'file exists'})")
    print("file size (MB):", round(f.stat().st_size / 1_000_000, 1))

    con = duckdb.connect()
    src = f"read_parquet('{f.as_posix()}')"

    print(con.execute(f"DESCRIBE SELECT * FROM {src}").df().to_string())
    print(con.execute(f"SELECT * FROM {src} LIMIT 5").df().to_string())

    year, month = map(int, MONTH.split("-"))
    start = dt.date(year, month, 1)
    end = dt.date(year + (month == 12), month % 12 + 1, 1)
    pu, do = cfg["pickup"], cfg["dropoff"]

    checks = [
        ("pickup time is null", f"{pu} IS NULL"),
        ("dropoff time is null", f"{do} IS NULL"),
        ("dropoff before pickup", f"{do} < {pu}"),
        ("pickup outisde this month", f"{pu} < DATE '{start}' OR {pu} >= DATE '{end}'"),
        ("pickup zone is null", "PULocationID IS NULL"),
        ("dropoff zone is null", "DOLocationID IS NULL"),
        ("pickup zone not in 1-265", "PULocationID < 1 OR PULocationID > 265"),
        ("dropoff zone not in 1-265", "DOLocationID < 1 OR DOLocationID > 265"),
    ] + cfg["extra"]

    select = ", ".join(f"COUNT(*) FILTER (WHERE ({cond}))" for _, cond in checks)
    counts = con.execute(f"SELECT COUNT(*), {select} FROM {src}").fetchone()
    total = counts[0]
    print(f"\nrows: {total:,}")
    print("problems:")
    for (label, _), n in zip(checks, counts[1:]):
        print(f"  {label:<30} {n:>12,} ({n / total:.2%})")

    dupes = con.execute(
        f"SELECT (SELECT COUNT(*) FROM {src}) "
        f"- (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM {src}))"
    ).fetchone()[0]
    print(f"  {'fully duplicated rows':<30} {dupes:>12,}")

if __name__ == "__main__":
    for taxi, cfg in TYPES.items():
        inspect(taxi, cfg)

