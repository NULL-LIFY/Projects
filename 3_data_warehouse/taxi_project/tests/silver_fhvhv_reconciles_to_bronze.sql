SELECT *
FROM (
  SELECT
    (SELECT COUNT(*) FROM {{ source('bronze', 'bronze_fhvhv') }}) AS bronze_rows,
    (SELECT COUNT(*) FROM {{ ref('silver_fhvhv') }})
      + (SELECT COUNT(*) FROM {{ ref('silver_fhvhv_rejects') }}) AS silver_rows
) AS counts
WHERE bronze_rows <> silver_rows