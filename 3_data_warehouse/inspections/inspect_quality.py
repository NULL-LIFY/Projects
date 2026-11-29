import duckdb

# Define the path to the Parquet file and establish a connection to DuckDB
PATH = "data/raw/trips/yellow_tripdata_2025-01.parquet"
con = duckdb.connect()
src = f"read_parquet('{PATH}')"

# Create a function to display the results of SQL queries with a title
def show(title,  sql):
    print(f"\n--- {title} ---")
    print(con.execute(sql).df().to_string())

show("SUMMARY OF EVERY COLUMN",
     f"SELECT column_name, column_type, min, max, avg, null_percentage FROM (SUMMARIZE SELECT * FROM {src})")

show("DATE RANGE (expect January 2025)",
     f"SELECT MIN(tpep_pickup_datetime) AS first_pickup, MAX(tpep_pickup_datetime) AS last_pickup FROM {src}")

show("PROBLEM COUNTS", f"""
    SELECT
      COUNT(*) AS total_rows,
      COUNT(*) FILTER (WHERE passenger_count IS NULL) AS null_passengers,
      COUNT(*) FILTER (WHERE passenger_count = 0) AS zero_passengers,
      COUNT(*) FILTER (WHERE trip_distance = 0) AS zero_distance,
      COUNT(*) FILTER (WHERE fare_amount < 0) AS negative_fare,
      COUNT(*) FILTER (WHERE total_amount <= 0) AS nonpositive_total,
      COUNT(*) FILTER (WHERE tpep_dropoff_datetime < tpep_pickup_datetime) AS dropoff_before_pickup,
      COUNT(*) FILTER (WHERE tpep_pickup_datetime < DATE '2025-01-01'
                          OR tpep_pickup_datetime >= DATE '2025-02-01') AS outside_month
    FROM {src}""")

show("TRIP DURATION IN MINUTES (percentiles)", f"""
    SELECT
      MIN(mins) AS min_mins,
      quantile_cont(mins, 0.50) AS median_mins,
      quantile_cont(mins, 0.99) AS p99_mins,
      MAX(mins) AS max_mins
    FROM (SELECT date_diff('minute', tpep_pickup_datetime, tpep_dropoff_datetime) AS mins FROM {src})""")

show("EXACT DUPLICATE ROWS", f"""
    SELECT (SELECT COUNT(*) FROM {src})
         - (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM {src})) AS duplicate_rows""")

