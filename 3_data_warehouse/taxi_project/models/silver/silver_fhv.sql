-- Good rows, plus direction outlier flag based on the 99.9th percentile
WITH good as (
  SELECT * EXCLUDE (reject_reason)
  FROM {{ ref('stg_fhv_trips') }}
  WHERE reject_reason IS NULL
),
thresholds AS (
  SELECT quantile_cont(trip_duration_min, 0.999) AS p_dur
  FROM good
)
SELECT
  good.*,
  COALESCE(trip_duration_min > p_dur, FALSE) AS is_outlier_duration
FROM good
CROSS JOIN thresholds