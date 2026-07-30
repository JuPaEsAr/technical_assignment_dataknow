"""
bronze.py — ADF pipeline pl_bronze_ingestion

Runs one Copy Activity per raw table:
  Source : ds_postgresql_source (schema=raw, table=<name>)
  Sink   : ds_adls_parquet      (layer=bronze, fileName=<name>.parquet)

Activities run in parallel (no dependencies between tables).
Adds _bronze_ingested_at column via additionalColumns.
"""

from azure.mgmt.datafactory.models import (
    PipelineResource,
    CopyActivity,
    DatasetReference,
    AzurePostgreSqlSource,
    ParquetSink,
    PipelineFolder,
)
from config import BRONZE, RAW_TABLES


def _ds(name: str, params: dict) -> DatasetReference:
    return DatasetReference(type="DatasetReference", reference_name=name, parameters=params)


def create_bronze_pipeline(adf_client, resource_group: str, adf_name: str) -> None:
    activities = []

    for table in RAW_TABLES:
        act = CopyActivity(
            name=f"copy_{table}",
            inputs=[_ds("ds_postgresql_source", {"tableName": table, "schemaName": "raw"})],
            outputs=[_ds("ds_adls_parquet", {"layer": BRONZE, "fileName": f"{table}.parquet"})],
            # Use a query so we can inject _bronze_ingested_at without additionalColumns
            # (AzurePostgreSqlSource does not support additionalColumns)
            source=AzurePostgreSqlSource(
                query=f"SELECT *, NOW() AS _bronze_ingested_at FROM raw.{table}"
            ),
            sink=ParquetSink(),
        )
        activities.append(act)

    pipeline = PipelineResource(
        activities=activities,
        folder=PipelineFolder(name="logitrack"),
        description=(
            "Bronze layer: full-load copy from PostgreSQL raw schema "
            "to ADLS Gen2 bronze container as Parquet (no transformations)."
        ),
    )
    adf_client.pipelines.create_or_update(
        resource_group, adf_name, "pl_bronze_ingestion", pipeline
    )
    print("  Created: pl_bronze_ingestion")
