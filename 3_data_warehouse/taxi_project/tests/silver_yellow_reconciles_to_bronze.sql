SELECT *
FROM (
  SELECT
    (SELECT COUNT(*) FROM {{ source('bronze', 'bronze_yellow') }}) AS bronze_rows,
    (SELECT COUNT(*) FROM {{ ref('silver_yellow') }})
      + (SELECT COUNT(*) FROM {{ ref('silver_yellow_rejects') }}) AS silver_rows
)
WHERE bronze_rows <> silver_rows