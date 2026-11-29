# This file is the log of negative findings and the action made throughout the data

## Taxi TLC trips
For Jan-2025 (2026-11-29)

Count of rows: 3475226

| Problem | Column name|
| --- | --- |
| 5 columns with missing rows | passenger_count, RatecodeID, store_and_fwd_flag, congestion_surcharge, Airport_fee|
| Pickup and dropoff time is outside the date range | tpep_pickup_datetime and tpep_dropoff_datetime|
| Zero passengers | passenger_count |
| Large trip distance | trip_distance|
| Large fare amount | fare_amount |
| Negative fees | fare_amount, extra, mta_tax, tip_amount, tolls_amount, improvement_surcharge, total_amount, congestion_surcharge, Airport_fee, cbd_congestion_fee |

## Taxi Zones
For Jan-2025 (2026-11-29)

Count of rows: 265

| Problem | Column name |
| --- | --- |
| There are names that have more than one id | Zone, location_ids |
