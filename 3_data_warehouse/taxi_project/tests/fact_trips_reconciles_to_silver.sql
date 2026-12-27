-- Passes when it returns no rows
WITH expected AS (
  SELECT 'yellow' AS taxi_type, COUNT(*) AS n FROM {{ ref('silver_yellow') }}
  UNION ALL
  SELECT 'green', COUNT(*) FROM {{ ref('silver_green') }}
  UNION ALL
  SELECT 'fhvhv', COUNT(*) FROM {{ ref('silver_fhvhv') }}
  UNION ALL
  SELECT 'fhv', COUNT(*) FROM {{ ref('silver_fhv') }}
),
actual AS (
  SELECT taxi_type, COUNT(*) AS n
  FROM {{ ref('fact_trips') }}
  GROUP BY taxi_type
)
SELECT taxi_type, e.n AS silver_rows, a.n AS fact_rows
FROM expected e
FULL JOIN actual a USING (taxi_type)
WHERE e.n IS DISTINCT FROM a.n