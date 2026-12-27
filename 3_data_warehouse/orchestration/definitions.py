from pathlib import Path

import dagster as dg
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets

project = DbtProject(
  project_dir=Path(__file__).resolve().parent.parent / "taxi_project",
  profiles_dir=Path.home() / ".dbt"
)
project.prepare_if_dev() # builds the dbt manifest when running 'dagster dev'

@dbt_assets(manifest=project.manifest_path)
def taxi_dbt_assets(context: dg.AssetExecutionContext, dbt: DbtCliResource):
  yield from dbt.cli(["build"], context=context).stream()

defs = dg.Definitions(
  assets=[taxi_dbt_assets],
  resources={"dbt": DbtCliResource(project_dir=project)},
)