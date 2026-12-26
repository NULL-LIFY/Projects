SELECT *
FROM (
  SELECT
    (SELECT COUNT(*) FROM {{ source('bronze', 'bronze_fhv') }}) AS bronze_rows,
    (SELECT COUNT(*) FROM {{ ref('silver_fhv') }})
      + (SELECT COUNT(*) FROM {{ ref('silver_fhv_rejects') }}) AS silver_rows
) AS counts
WHERE bronze_rows <> silver_rows