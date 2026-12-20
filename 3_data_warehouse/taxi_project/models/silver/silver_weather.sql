WITH deduped as (
  -- each monthly file includes one extra day, so some hours appear twice;
  -- keep one row per UTC hour
  SELECT *
  FROM {{ source('bronze', 'bronze_weather') }}
  QUALIFY ROW_NUMBER() OVER (PARTITION BY time ORDER BY _loaded_at, _source_file) = 1
)
SELECT 
  -- bronze time is GMT; trips are in New York locato time
  (d.time AT TIME ZONE 'UTC') AT TIME ZONE 'America/New_York' AS weather_hour_ny,
  d.time AS weather_hour_utc,
  d.temperature_2m AS temperature_c,
  d.precipitation AS precipitation_mm,
  d.weather_code,
  c.description AS weather_description
FROM deduped AS d
LEFT JOIN {{ ref('wmo_weather_codes') }} AS c
  ON d.weather_code = c.weather_code