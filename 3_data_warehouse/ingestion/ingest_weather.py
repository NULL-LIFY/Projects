import calendar
import datetime as dt
import json

from common import RAW, connect, download, load_file

URL = "https://archive-api.open-meteo.com/v1/archive"
MONTHS = ["2025-01", "2025-02", "2025-03"] # "YYYY-MM" strings to ingest
BASE_PARAMS = {
  "latitude": 40.7128,  # New York City
  "longitude": -74.0060,
  "hourly": "temperature_2m,precipitation,weather_code",
  "timezone": "GMT", # timestamps are UTC; convert to New York time in silver
}

def month_range(m):
  """Return the first and last date to request from the API for one month.
  
  Arguments:
    m (str): A month as "YYY-MM", e.g. "2025-01".
    
  Returns:
    tuple[date, date]: The first day of the month, and the day AFTER the
    last day of the month. The extra day is needed because late-evening
    New York hours falls on the next day in UTC.
  """
  year, month = map(int, m.split("-"))
  first = dt.date(year, month, 1)
  last = dt.date(year, month, calendar.monthrange(year, month)[1])
  return first, last + dt.timedelta(days=1)

def main():
  """Download Open-Meteo hourly weather for every month in MONTHS and load it.
  
  Each month is saved as a JSON file under data/raw/weather/ and loaded into
  bronze_weather with one row per hour. Because of the extra day requested in
  month_range(), some hours appear in two files; that overlap is removed later
  in the silver layer, not here.
  
  Arguments:
    None. Months come from MONTHS and the request settings from BASE_PARAMS.
    
  Returns:
    None. Prints the status of each month and the total row count of
    bronze_weather.
  """

  con = connect()
  for m in MONTHS:
    start, end = month_range(m)
    params = {**BASE_PARAMS, "start_date": start.isoformat(), "end_date": end.isoformat()}
    path = RAW / "weather" / f"weather_{m}.json"
    got = download(URL, path, params=params)

    # the API returns one list per column; unnest turns each list into rows
    data = json.loads(path.read_text(encoding="utf-8"))
    cols = [k for k in data["hourly"] if k != "time"]
    select_sql = (
      "SELECT unnest(hourly.time)::TIMESTAMP AS time, "
      + ", ".join(f"unnest(hourly.{c}) AS {c}" for c in cols)
      + f" FROM read_json('{path.as_posix()}')"
    )
    status = load_file(con, "bronze_weather", path.name, select_sql)
    print(f"{m}: {'downloaded' if got else 'file exists'}, {status}")
  n = con.execute("SELECT COUNT(*) FROM bronze_weather").fetchone()[0]
  print(f"bronze_weather rows: {n:,}")

if __name__ == "__main__":
  main()