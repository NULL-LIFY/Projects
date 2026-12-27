-- Grain: one row per date, taxi type and pickup borough
SELECT
  f.pickup_date,
  f.taxi_type,
  COALESCE(z.borough, 'Unknown') AS pickup_borough,
  COUNT(*) AS trips,
  AVG(f.trip_duration_min)
    FILTER (WHERE NOT f.is_outlier_duration) AS avg_duration_min,
  SUM(f.fare_amount) AS total_fare
FROM {{ ref('fact_trips') }} AS f
LEFT JOIN {{ ref('silver_zones')}} AS z
  ON f.pu_zone_id = z.location_id
GROUP BY ALL