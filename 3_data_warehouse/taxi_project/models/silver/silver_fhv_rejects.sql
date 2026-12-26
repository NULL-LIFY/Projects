-- Rowa that broke a hard rule, with a reason
SELECT *
FROM {{ ref('stg_fhv_trips') }}
WHERE reject_reason IS NOT NULL