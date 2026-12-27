-- Grain: one row per New York hour and taxi type
WITH hourly AS (
  SELECT
    pickup_hour_ny,
    taxi_type,
    COUNT(*) AS trips
  FROM {{ ref('fact_trips') }}
  GROUP BY ALL
)
SELECT
  h.pickup_hour_ny,
  h.pickup_hour_ny::DATE AS pickup_date,
  HOUR(h.pickup_hour_ny) AS hour_of_day,
  DAYNAME(h.pickup_hour_ny) AS day_name,
  h.taxi_type,
  h.trips,
  w.temperature_c,
  w.precipitation_mm,
  w.precipitation_mm > 0 AS is_wet_hour,
  w.weather_description
FROM hourly AS h
LEFT JOIN {{ ref('silver_weather') }} AS w
  ON h.pickup_hour_ny = w.weather_hour_ny