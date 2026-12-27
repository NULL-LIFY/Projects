-- Passes when it returns no rows
SELECT mart_trips, fact_rows
FROM (
  SELECT
    (SELECT SUM(trips) FROM {{ ref('agg_daily_trips') }}) AS mart_trips,
    (SELECT COUNT(*) FROM {{ ref('fact_trips') }}) AS fact_rows
)
WHERE mart_trips IS DISTINCT FROM fact_rows