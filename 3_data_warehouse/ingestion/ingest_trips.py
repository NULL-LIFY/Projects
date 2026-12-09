from common import TAXI_TYPES, connect, download, load_file, trip_file

MONTHS = [(2025, 1), (2025, 2), (2025, 3)] # List of (year, month) tuples to ingest

def main():
    """Download and load every taxi type for every month in MONTHS.

    Arguments:
        None. Taxi types come from TAXI_TYPES in common.py and months from
        MONTHS above. To test one type at a time, temporarily remove the
        others from TAXI_TYPES.

    Returns:
        None. Prints the status of each file and the row count of each table.
    """
    con = connect()
    for taxi_type, cfg in TAXI_TYPES.items():
        table = cfg["table"]
        print(f"\n--- {taxi_type} taxi ---")
        for year, month in MONTHS:
            name, url, path = trip_file(taxi_type, year, month)
            got = download(url, path)
            status = load_file(con, table, name,
                               f"SELECT * FROM read_parquet('{path.as_posix()}')")
            print(f"{year}-{month:02d}: {'downloaded' if got else 'file exists'}, {status}")
            n = con.execute(f"SELECT COUNT(*) FROM {table} WHERE _source_file = ?", [name]).fetchone()[0]
            print(f"  {table} rows for {name}: {n:,}")

if __name__ == "__main__":
    main()