SELECT *
FROM (
  SELECT
    (SELECT COUNT(*) FROM {{ source('bronze', 'bronze_green') }}) AS bronze_rows,
    (SELECT COUNT(*) FROM {{ ref('silver_green') }}) 
      + (SELECT COUNT(*) FROM {{ ref('silver_green_rejects') }}) AS silver_rows
)
WHERE bronze_rows <> silver_rows