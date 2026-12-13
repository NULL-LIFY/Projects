from common import RAW, TAXI_TYPES, connect

def main():
  con = connect()
 
  for taxi_type, cfg in TAXI_TYPES.items():
    table = cfg["table"]
    print(f"\nTRIPS ({taxi_type}): bronze rows per file vs the source Parquet file")
    for name, n in con.execute(
      f"SELECT _source_file, COUNT(*) FROM {table} GROUP BY 1 ORDER BY 1").fetchall():
        path = RAW / taxi_type / name
        src = con.execute(
           f"SELECT COUNT(*) FROM read_parquet('{path.as_posix()}')").fetchone()[0]
        print(f"  {name}: bronze={n:,} source={src:,} {'OK' if n == src else 'MISMATCH'}")

  print("\nZONES: rows, distinct IDs")
  print(" ", con.execute("SELECT COUNT(*), COUNT(DISTINCT LocationID) FROM bronze_zones").fetchone())

  print("\nWEATHER: rows and time range per file")
  for row in con.execute("""
    SELECT _source_file, COUNT(*), MIN(time), MAX(time)
    FROM bronze_weather GROUP BY 1 ORDER BY 1""").fetchall():
    print(" ", row)
  dups = con.execute("SELECT COUNT(*) - COUNT(DISTINCT time) FROM bronze_weather").fetchone()[0]
  print(f"  hours that appear in more than one file (expected overlap): {dups}")

if __name__ == "__main__":
   main()