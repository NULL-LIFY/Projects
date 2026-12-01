import json
import pathlib
import requests
import pandas as pd

URL = "https://archive-api.open-meteo.com/v1/archive"
PARAMS = {
    "latitude": 40.7128,
    "longitude": -74.0060,
    "start_date": "2024-12-31",
    "end_date": "2025-02-01",
    "hourly": "temperature_2m,precipitation,weathercode",
    "timezone": "GMT"
}

FOLDER = pathlib.Path("data/raw/weather")
FOLDER.mkdir(parents=True, exist_ok=True)
f = FOLDER / "inspect_weather_2025-01.json"

# Download the weather data if it doesn't exist
if not f.exists():
    print("calling API...")
    r = requests.get(URL, params=PARAMS, timeout=60)
    r.raise_for_status()
    f.write_text(r.text, encoding="utf-8")
print("file size (KB):", round(f.stat().st_size / 1000, 1))

# Load the JSON data from the file
data = json.loads(f.read_text(encoding="utf-8"))

# Inspect the metadata and units
for k in ["latitude", "longitude", "elevation", "timezone", "utc_offset_seconds"]:
    print(k, "=", data.get(k))
print("units:", data["hourly_units"])

# Create a DataFrame from the hourly data and convert the time column to datetime
df = pd.DataFrame(data["hourly"])
df["time"] = pd.to_datetime(df["time"])

# Inspect the data
print("rows:", len(df))
print("first", df["time"].min(), "| last:", df["time"].max())

# Check that the number of rows matches the expected number of hourly rows for the requested date range
start = pd.Timestamp(PARAMS["start_date"])
end = pd.Timestamp(PARAMS["end_date"])
expected_rows = ((end - start).days + 1) * 24
print("expected hourly rows for the requested dates:", expected_rows)
print("row count matches expected:", len(df) == expected_rows)

# Inspect the DataFrame for duplicates, missing values, and gaps in the time series
print(df.head().to_string())
print(df.isna().sum().to_string())

# Check for duplicate timestamps and gaps in the time series
gaps = df["time"].diff().dropna()
print("duplicate timestamps:", int(df["time"].duplicated().sum()))
print("steps that are not exactly 1 hour:", int((gaps != pd.Timedelta(hours=1)).sum()))

# Inspect the weather data for temperature, precipitation, and weather codes
print(df[["temperature_2m", "precipitation"]].describe().to_string())
print("hours with precipitation > 0:", int((df["precipitation"] > 0).sum()))