# NYC Taxi & Ride-Hail Data Pipeline

An end-to-end pipeline that turns **77 million raw NYC trip records** (January to March 2025) and hourly weather data into tested tables and a Power BI dashboard. It runs locally on one machine.

![Pipeline diagram](docs/taxi_data_pipeline.gif)

## Highlights

- **Scale:** 77.3M trips from four services (Yellow, Green, FHV, high-volume FHV) in DuckDB.
- **Medallion architecture:** Bronze (raw), Silver (cleaned), Gold (fact table and marts).
- **Data quality:** 54 dbt data tests, including row-count reconciliation between layers.
- **No silent data loss:** 99,217 invalid rows are kept in reject tables with a reason.
- **Safe re-runs:** ingestion skips trip and weather files that are already loaded.
- **Orchestration:** Dagster runs ingestion and dbt as one asset graph.

## Tech stack

| Area | Tools |
|---|---|
| Ingestion | Python, Requests |
| Storage | DuckDB |
| Transformation and testing | dbt (dbt-duckdb), SQL |
| Orchestration | Dagster |
| Reporting | Power BI |

## Data sources

- [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page): monthly Parquet files and the taxi zone lookup (CSV)
- [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api): hourly weather for New York City

## Data model

| Table | One row per |
|---|---|
| `fact_trips` | trip, across all four services |
| `agg_daily_trips` | date, service and pickup borough |
| `agg_hourly_trips_weather` | New York hour and service, with weather |

## Engineering decisions

- **Flag or reject:** impossible records (such as a dropoff before the pickup) are rejected. Unusual but plausible ones are kept and flagged.
- **Rules per service:** each source has different columns and quality problems, so each has its own staging and cleaning logic.
- **Time zones:** weather arrives in GMT and is converted to New York time, with overlapping hours deduplicated before the join.

## Dashboard

![Power BI dashboard](3_data_warehouse/illustrations/Dashboard.png)

- March had 26.87M trips, up 9.6% from February, but the daily average fell 1.01%. The longer month explains the increase.
- Saturday is the busiest day and 6 PM the busiest hour.
- Manhattan has the most pickups per day.

**Limitation:** about 84% of FHV trips have no known pickup borough, and FHV has no fare data.

## Run it

Requires Python 3.11.

1. Install the dependencies:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Add a `taxi_project` profile to `~/.dbt/profiles.yml`, using the path to your clone:
   ```yaml
   taxi_project:
     target: dev
     outputs:
       dev:
         type: duckdb
         path: C:/path/to/project/taxi.duckdb
         schema: main
   ```
3. Start Dagster, open http://127.0.0.1:3000 and select **Materialize all**:
   ```bash
   dagster dev -f orchestration/definitions.py
   ```
4. Export the Gold marts for Power BI:
   ```bash
   python dashboard/export_gold.py
   ```

## Project structure

```
ingestion/       Python scripts that load the Bronze tables
taxi_project/    dbt models, seeds and tests (Silver and Gold)
orchestration/   Dagster definitions
dashboard/       Gold export for Power BI
illustrations/            Diagram and dashboard images
```

## Author

**Renzo Alporha**
