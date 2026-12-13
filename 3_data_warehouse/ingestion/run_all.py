import ingest_trips
import ingest_weather
import ingest_zones

for module in (ingest_zones, ingest_trips, ingest_weather):
  print(f"\n=== {module.__name__} ===")
  module.main()