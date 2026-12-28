"""Dagster definitions for the NYC taxi pipeline.

Connects two layers into one asset graph:
  bronze           - the Python ingestion scripts in the ingestion folder
  silver and gold  - the dbt models and tests in taxi_project

The bronze asset names match the dbt sources, which is how Dagster knows
that the dbt models depend on the ingestion steps.

Run from the 3_data_warehouse folder:
  dagster dev -f orchestration/definitions.py
"""

import sys
from pathlib import Path

import dagster as dg
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets

# the 3_data_warehouse folder (one level above orchestration)
ROOT = Path(__file__).resolve().parent.parent

# The ingestion scripts import each other by plain name (from common import ...),
# so their folder has to be on Python's search path before importing them
sys.path.insert(0, str(ROOT / "ingestion"))
import ingest_trips
import ingest_weather
import ingest_zones

# profiles.yml lives in the user's .dbt folder, not inside the dbt project
project = DbtProject(
    project_dir=ROOT / "taxi_project",
    profiles_dir=Path.home() / ".dbt",
)
# Under `dagster dev`, rebuild the manifest (dbt's list of models and their
# dependencies) so model changes are picked up on reload
project.prepare_if_dev()


@dg.multi_asset(specs=[dg.AssetSpec(["bronze", "bronze_zones"])])
def ingest_zones_asset():
    """Load the taxi zone lookup into bronze_zones.

    The table is small, so it is rebuilt completely on every run.
    """
    ingest_zones.main()


# One function, four assets: a single run of the script loads all taxi types
@dg.multi_asset(specs=[
    dg.AssetSpec(["bronze", f"bronze_{t}"])
    for t in ("yellow", "green", "fhv", "fhvhv")
])
def ingest_trips_asset():
    """Download and load the monthly trip files for all four taxi types.

    Safe to re-run: files already downloaded or loaded are skipped.
    """
    ingest_trips.main()


@dg.multi_asset(specs=[dg.AssetSpec(["bronze", "bronze_weather"])])
def ingest_weather_asset():
    """Download and load the hourly weather data, one file per month.

    Safe to re-run: files already downloaded or loaded are skipped.
    """
    ingest_weather.main()


# Turns every dbt model and seed in the manifest into a Dagster asset
@dbt_assets(manifest=project.manifest_path)
def taxi_dbt_assets(context: dg.AssetExecutionContext, dbt: DbtCliResource):
    """Run `dbt build` (models and their tests) for the selected assets.

    Arguments:
        context: Information about the current run, including the selection.
        dbt: The resource that runs dbt commands.

    Yields:
        Dagster events, reported while dbt is running.
    """
    yield from dbt.cli(["build"], context=context).stream()


# Everything Dagster loads from this file
defs = dg.Definitions(
    assets=[ingest_zones_asset, ingest_trips_asset,
            ingest_weather_asset, taxi_dbt_assets],
    # the key "dbt" must match the dbt parameter of taxi_dbt_assets
    resources={"dbt": DbtCliResource(project_dir=project)},
    # DuckDB allows one writing process at a time, so run steps one by one
    executor=dg.in_process_executor,
)