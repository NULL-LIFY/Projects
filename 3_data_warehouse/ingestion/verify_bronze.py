from common import RAW, TAXI_TYPES, connect


def main():
  """Check that the bronze tables match the source files they were loaded from.

  Three checks are run:
    1. Trips: for every taxi type, compare the row count loaded per file in
       the bronze table against the row count of the original Parquet file.
    2. Zones: count the rows and the distinct LocationIDs in bronze_zones.
    3. Weather: show the row count and time range loaded from each JSON file,
       and count hours that appear in more than one file.

  Arguments:
    None. Taxi types and table names come from TAXI_TYPES in common.py, and
    the raw files are looked up under RAW.

  Returns:
    None. Prints the results; a row count mismatch is flagged as "MISMATCH".
  """
  con = connect()

  for taxi_type, cfg in TAXI_TYPES.items():
    table = cfg["table"]
    print(f"\nTRIPS ({taxi_type}): bronze rows per file vs the source Parquet file")
    # _source_file is the audit column added by load_file() in common.py
    for name, n in con.execute(
      f"SELECT _source_file, COUNT(*) FROM {table} GROUP BY 1 ORDER BY 1").fetchall():
        path = RAW / taxi_type / name
        src = con.execute(
           f"SELECT COUNT(*) FROM read_parquet('{path.as_posix()}')").fetchone()[0]
        print(f"  {name}: bronze={n:,} source={src:,} {'OK' if n == src else 'MISMATCH'}")

  # Rows == distinct IDs means LocationID is unique, so it is safe as a join key
  print("\nZONES: rows, distinct IDs")
  print(" ", con.execute("SELECT COUNT(*), COUNT(DISTINCT LocationID) FROM bronze_zones").fetchone())

  print("\nWEATHER: rows and time range per file")
  for row in con.execute("""
    SELECT _source_file, COUNT(*), MIN(time), MAX(time)
    FROM bronze_weather GROUP BY 1 ORDER BY 1""").fetchall():
    print(" ", row)

  # Each file includes one extra day at the end (see month_range in
  # ingest_weather.py), so overlap with the next file is expected
  dups = con.execute("SELECT COUNT(*) - COUNT(DISTINCT time) FROM bronze_weather").fetchone()[0]
  print(f"  hours that appear in more than one file (expected overlap): {dups}")


if __name__ == "__main__":
   main()