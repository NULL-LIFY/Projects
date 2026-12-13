# Common utilities for data ingestion
import pathlib

import duckdb
import requests

# Path to the root of the project, raw data directory, and database file
ROOT = pathlib.Path(__file__).resolve().parent.parent   # the 3_data_warehouse folder
RAW = ROOT / "data" / "raw"
DB_PATH = ROOT / "taxi.duckdb"

# TLC source and the taxi types to ingest
BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"

TAXI_TYPES = {
    "yellow": {"prefix": "yellow", "table": "bronze_yellow"},
    "green":  {"prefix": "green",  "table": "bronze_green"},
    "fhv":    {"prefix": "fhv",    "table": "bronze_fhv"},
    "fhvhv":  {"prefix": "fhvhv",  "table": "bronze_fhvhv"},
}


# Function to connect to the DuckDB database
def connect():
    """Open a connection to the DuckDB warehouse file (taxi.duckdb).

    Arguments:
        None. The file location comes from the DB_PATH constant above.
        DuckDB creates the file if it doesn't exist yet.

    Returns:
        A DuckDB connection object, used as `con` in the other functions.
    """
    return duckdb.connect(str(DB_PATH))


# Function to download a file from a URL to a destination path
def download(url, dest, params=None, timeout=120):
    """Download a URL to a local file, but only if that file isn't there yet.

    The data is first written to a temporary ".part" file and renamed at the
    end, so a failed or interrupted download never leaves a half-finished file
    under the real name.

    Arguments:
        url (str): The web address to download from.
        dest (str or Path): Where to save the file. Missing parent folders are
            created automatically. If this file already exists, nothing is
            downloaded.
        params (dict, optional): Query-string parameters added to the URL, for
            example the latitude, longitude, and dates for the Open-Meteo API.
            Leave as None for plain file downloads like the TLC Parquet files.
        timeout (int, optional): Seconds to wait for the server before giving
            up. Default is 120.

    Returns:
        bool: True if a new file was downloaded, False if it already existed.

    Raises:
        requests.HTTPError: If the server answers with an error status
            (the status code and the start of the response body are printed first).
    """
    dest = pathlib.Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return False
    tmp = dest.with_suffix(".part")
    with requests.get(url, params=params, stream=True, timeout=timeout) as r:
        if not r.ok:
            print(r.status_code, r.text[:500])
        r.raise_for_status()
        with open(tmp, "wb") as out:
            for chunk in r.iter_content(1024 * 1024):
                out.write(chunk)
    tmp.rename(dest)  # only a complete download gets the real name
    return True


# Function to get the file name, URL, and local path for a taxi type and month
def trip_file(taxi_type, year, month):
    """Return (file_name, url, local_path) for one taxi type and month.

    Arguments:
        taxi_type (str): A key of TAXI_TYPES: "yellow", "green", "fhv", or "fhvhv".
        year (int): Four-digit year, e.g. 2025.
        month (int): Month number 1-12 (zero-padded automatically).
    """
    prefix = TAXI_TYPES[taxi_type]["prefix"]
    name = f"{prefix}_tripdata_{year}-{month:02d}.parquet"
    return name, f"{BASE_URL}/{name}", RAW / taxi_type / name


def load_file(con, table, source_name, select_sql):
    """Append one source file's rows to a bronze table, exactly once.

    Two audit columns are added to every row: _source_file (which file the row
    came from) and _loaded_at (when it was loaded). If the table doesn't exist,
    it is created from the first file. If a later file has columns the table
    doesn't have, those columns are added automatically. A file that was
    already loaded is skipped, so re-running is safe. The insert runs inside a
    transaction, so a failure leaves the table untouched.

    Arguments:
        con: A DuckDB connection, from connect().
        table (str): Name of the bronze table to load into, e.g. "bronze_yellow".
        source_name (str): A unique label for this file, usually the file name,
            e.g. "yellow_tripdata_2025-01.parquet". It is stored in
            _source_file and used to detect files that were already loaded.
        select_sql (str): A SELECT statement that reads the file and returns its
            rows, e.g. "SELECT * FROM read_parquet('path/to/file.parquet')".

    Returns:
        str: What happened: "created table and loaded", "skipped (already
        loaded)", or "loaded".

    Prints:
        A line for each new column found, and a WARNING for each column whose
        data type differs from the one already in the table.
    """
    wrapped = (f"SELECT *, '{source_name}' AS _source_file, now() AS _loaded_at "
               f"FROM ({select_sql})")

    # Count the number of rows in the source file, for reporting
    src_rows = con.execute(f"SELECT COUNT(*) FROM ({select_sql})").fetchone()[0]

    exists = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?", [table]
    ).fetchone()[0]
    if not exists:
        con.execute(f"CREATE TABLE {table} AS {wrapped}")
        return f"created table and loaded ({src_rows:,} rows)"

    already = con.execute(
        f"SELECT COUNT(*) FROM {table} WHERE _source_file = ?", [source_name]
    ).fetchone()[0]
    if already == src_rows:
        return f"skipped (already loaded, {already:,} rows match source)"

    # column names are lowercased because DuckDB treats them as case-insensitive
    # (TLC sometimes changes capitalization, e.g. Airport_fee vs airport_fee)
    have = {r[0].lower(): r[1] for r in con.execute(f"DESCRIBE {table}").fetchall()}
    con.execute("BEGIN")
    try:
        for name, typ, *_ in con.execute(f"DESCRIBE ({wrapped})").fetchall():
            if name.lower() not in have:
                con.execute(f'ALTER TABLE {table} ADD COLUMN "{name}" {typ}')
                print(f"    new column in {source_name}: {name} ({typ})")
            elif have[name.lower()] != typ:
                print(f"    WARNING type differs for {name}: table has {have[name.lower()]}, file has {typ}")
        con.execute(f"INSERT INTO {table} BY NAME {wrapped}")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    if already:
        return f"RELOADED (had {already:,}, source {src_rows:,})"
    return f"loaded ({src_rows:,} rows)"