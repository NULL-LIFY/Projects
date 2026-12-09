from common import RAW, connect, download

URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"

def main():
    """Download the TLC taxi zone lookup CSV and load it into bronze_zones.
    
    The zone table is tiny, so it is rebuilt completely on every run
    (CREATE OR REPLACE) instead of being appended to. The CSV is only
    downloaded the first time; later runs reuse the saved copy.
    
    After loading, the table is checked against the source: the row count must
    match the CSV, and LocationID must be unique. If either check fails, the
    script stops with an error.
    
    Arguments:
        None. The source URL and save location are set by the URL constant
        and RAW / "zones" / "taxi_zone_lookup.csv".
        
    Returns:
        None. Prints whether the file was downloaded or already existed,
        and the row counts checked.
    """
    path = RAW / "zones" / "taxi_zone_lookup.csv"
    got = download(URL, path)
    con = connect()

    select_sql = f"SELECT * FROM read_csv('{path.as_posix()}', all_varchar=True)"
    src_rows = con.execute(f"SELECT COUNT(*) FROM ({select_sql})").fetchone()[0]

    # small lookup table: rebuild it completely on every run
    con.execute(f"""
    CREATE OR REPLACE TABLE bronze_zones AS
    SELECT *, 'taxi_zone_lookup.csv' AS _source_file, now() AS _loaded_at
    FROM ({select_sql})
    """)

    rows, distinct_ids = con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT LocationID) FROM bronze_zones"
    ).fetchone()
    print(f"zones: {'downloaded' if got else 'file exists'}, "
          f"loaded {rows:,} rows, (source {src_rows:,}), {distinct_ids:,} distinct LocationIDs")

    if rows != src_rows:
        raise RuntimeError(f"bronze_zones has {rows} rows but the CSV has {src_rows}")
    if rows != distinct_ids:
        raise RuntimeError(f"LocationID is not unique: {rows} rows, {distinct_ids} distinct IDs")

if __name__ == "__main__":
    main()