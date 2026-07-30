"""
datasets.py — Create ADF datasets for Bronze, Silver and Gold.

Datasets created:
  ds_postgresql_source      — parameterised Copy Activity source (tableName, schemaName)
  ds_adls_parquet           — parameterised Copy Activity sink   (layer, fileName)
  ds_bronze_{table}         — concrete ADLS parquet per table in bronze container (for Data Flows)
  ds_silver_{table}         — concrete ADLS parquet per table in silver container (for Data Flows)
  ds_gold_{kpi}             — concrete ADLS parquet per KPI in gold container     (for Data Flows)

ADF Mapping Data Flows cannot resolve dataset parameters at runtime; they require concrete
(non-parameterised) dataset references. The parameterised datasets are used only by Copy Activities.
"""

from azure.mgmt.datafactory.models import (
    DatasetResource,
    AzurePostgreSqlTableDataset,
    ParquetDataset,
    LinkedServiceReference,
    AzureBlobFSLocation,
    DatasetFolder,
    ParameterSpecification,
)
from config import LS_POSTGRESQL, LS_ADLS, BRONZE, SILVER, GOLD, RAW_TABLES

GOLD_KPIS = [
    "kpi_delivery_rate",
    "kpi_driver_score",
    "kpi_failure_patterns",
    "kpi_zone_delays",
    "kpi_traceability",
]


def _ls(name: str) -> LinkedServiceReference:
    return LinkedServiceReference(type="LinkedServiceReference", reference_name=name)


def _make_bronze_file_dataset(table: str) -> DatasetResource:
    """Bronze source read by Silver Data Flows: single file written by CopyActivity."""
    return DatasetResource(
        properties=ParquetDataset(
            linked_service_name=_ls(LS_ADLS),
            location=AzureBlobFSLocation(
                file_system=BRONZE,
                file_name=f"{table}.parquet",
            ),
            compression_codec="snappy",
            folder=DatasetFolder(name="logitrack/bronze"),
        )
    )


def _make_dataflow_folder_dataset(layer: str, name: str) -> DatasetResource:
    """Data Flow sink/source: folder-based (Data Flows write part-files to a directory)."""
    return DatasetResource(
        properties=ParquetDataset(
            linked_service_name=_ls(LS_ADLS),
            location=AzureBlobFSLocation(
                file_system=layer,
                folder_path=name,
            ),
            compression_codec="snappy",
            folder=DatasetFolder(name=f"logitrack/{layer}"),
        )
    )


def create_datasets(adf_client, resource_group: str, adf_name: str) -> None:
    # ── PostgreSQL source (parameterised — used by Copy Activities only) ──────
    pg_dataset = DatasetResource(
        properties=AzurePostgreSqlTableDataset(
            linked_service_name=_ls(LS_POSTGRESQL),
            table={"value": "@concat(dataset().schemaName, '.', dataset().tableName)", "type": "Expression"},
            parameters={
                "tableName":  ParameterSpecification(type="String"),
                "schemaName": ParameterSpecification(type="String", default_value="raw"),
            },
            folder=DatasetFolder(name="logitrack/sources"),
        )
    )
    adf_client.datasets.create_or_update(
        resource_group, adf_name, "ds_postgresql_source", pg_dataset
    )
    print("  Created: ds_postgresql_source")

    # ── ADLS Gen2 Parquet parameterised (used by Copy Activities only) ────────
    adls_param = DatasetResource(
        properties=ParquetDataset(
            linked_service_name=_ls(LS_ADLS),
            location=AzureBlobFSLocation(
                file_system={"value": "@dataset().layer",    "type": "Expression"},
                file_name=  {"value": "@dataset().fileName", "type": "Expression"},
            ),
            compression_codec="snappy",
            parameters={
                "layer":    ParameterSpecification(type="String"),
                "fileName": ParameterSpecification(type="String"),
            },
            folder=DatasetFolder(name="logitrack/adls"),
        )
    )
    adf_client.datasets.create_or_update(
        resource_group, adf_name, "ds_adls_parquet", adls_param
    )
    print("  Created: ds_adls_parquet")

    # ── Concrete bronze source datasets (single file, for Data Flow sources) ──
    for table in RAW_TABLES:
        ds_name = f"ds_bronze_{table}"
        adf_client.datasets.create_or_update(
            resource_group, adf_name, ds_name,
            _make_bronze_file_dataset(table),
        )
        print(f"  Created: {ds_name}")

    # ── Concrete silver datasets (folder-based, for Data Flow sinks/sources) ──
    for table in RAW_TABLES:
        ds_name = f"ds_silver_{table}"
        adf_client.datasets.create_or_update(
            resource_group, adf_name, ds_name,
            _make_dataflow_folder_dataset(SILVER, table),
        )
        print(f"  Created: {ds_name}")

    # ── Concrete gold datasets (folder-based, for Data Flow sinks) ────────────
    for kpi in GOLD_KPIS:
        ds_name = f"ds_gold_{kpi}"
        adf_client.datasets.create_or_update(
            resource_group, adf_name, ds_name,
            _make_dataflow_folder_dataset(GOLD, kpi),
        )
        print(f"  Created: {ds_name}")
