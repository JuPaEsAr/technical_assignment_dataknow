"""
silver.py — ADF Mapping Data Flow + pipeline for the Silver layer.

Transformations applied to tms_envios (main fact table):
  1. Deduplication on id_envio          (removes ANOMALY-1: 50 duplicate rows)
  2. flag_date_inversion                (surfaces ANOMALY-2: fec_entrega_real < fec_recepcion)
  3. flag_weight_anomaly                (surfaces ANOMALY-3: peso_kg <= 0 or > 500)
  4. dias_entrega computed column       (delivery days, used by Gold aggregations)
  5. _silver_processed_at timestamp

All other tables are passed through with only a _silver_processed_at column added.
"""

from azure.mgmt.datafactory.models import (
    DataFlowResource,
    MappingDataFlow,
    DataFlowSource,
    DataFlowSink,
    DataFlowFolder,
    Transformation,
    DatasetReference,
    PipelineResource,
    ExecuteDataFlowActivity,
    DataFlowReference,
    DataFlowStagingInfo,
    LinkedServiceReference,
    PipelineFolder,
    DependencyCondition,
    ActivityDependency,
)
from config import BRONZE, SILVER, RAW_TABLES, LS_ADLS

# ── Data Flow script (ADF DSL) ────────────────────────────────────────────────
# tms_envios receives full transformation; remaining tables get a passthrough
# with a _silver_processed_at column added.

_ENVIOS_SCRIPT = """\
source(output(
        id_envio as string,
        id_conductor as string,
        id_remitente as string,
        id_destinatario as string,
        id_zona as string,
        fec_recepcion as date,
        fec_entrega_prometida as date,
        fec_entrega_real as date,
        estado_envio as string,
        tipo_paquete as string,
        peso_kg as double,
        volumen_cm3 as double,
        valor_declarado as double,
        nombre_receptor as string,
        intentos_entrega as integer
    ),
    allowSchemaDrift: true,
    validateSchema: false,
    ignoreNoFilesFound: false,
    format: 'parquet') ~> BronzeEnvios
BronzeEnvios window(over(id_envio),
    asc(fec_recepcion, true),
    rn = rowNumber()) ~> RankByEnvio
RankByEnvio filter(rn == 1) ~> Deduplicated
Deduplicated derive(
        flag_date_inversion = case(
            !isNull(fec_entrega_real) && !isNull(fec_recepcion),
            fec_entrega_real < fec_recepcion,
            false()
        ),
        flag_weight_anomaly = case(
            !isNull(peso_kg),
            peso_kg <= 0 || peso_kg > 500,
            false()
        ),
        dias_entrega = case(
            !isNull(fec_entrega_real) && !isNull(fec_recepcion),
            toInteger(toLong(fec_entrega_real) - toLong(fec_recepcion)),
            toInteger(null())
        ),
        silver_processed_at = currentTimestamp()
    ) ~> WithQualityFlags
WithQualityFlags sink(
    allowSchemaDrift: true,
    validateSchema: false,
    format: 'parquet',
    skipDuplicateMapInputs: true,
    skipDuplicateMapOutputs: true) ~> SilverEnvios\
"""

_PASSTHROUGH_SCRIPT_TMPL = """\
source(allowSchemaDrift: true,
    validateSchema: false,
    ignoreNoFilesFound: false,
    format: 'parquet') ~> BronzeSource
BronzeSource derive(silver_processed_at = currentTimestamp()) ~> WithTimestamp
WithTimestamp sink(
    allowSchemaDrift: true,
    validateSchema: false,
    format: 'parquet',
    skipDuplicateMapInputs: true,
    skipDuplicateMapOutputs: true) ~> SilverSink\
"""


def _ds_ref(name: str) -> DatasetReference:
    # Concrete datasets (no parameters) — required by ADF Mapping Data Flows
    return DatasetReference(type="DatasetReference", reference_name=name)


def _src(alias: str, table: str, layer: str) -> DataFlowSource:
    return DataFlowSource(
        name=alias,
        dataset=_ds_ref(f"ds_{layer}_{table}"),
    )


def _snk(alias: str, table: str, layer: str) -> DataFlowSink:
    return DataFlowSink(
        name=alias,
        dataset=_ds_ref(f"ds_{layer}_{table}"),
    )


def create_silver_pipeline(adf_client, resource_group: str, adf_name: str) -> None:
    df_activities = []

    # ── Data flow for tms_envios (full transformation) ────────────────────────
    df_envios = DataFlowResource(
        properties=MappingDataFlow(
            sources=[_src("BronzeEnvios", "tms_envios", BRONZE)],
            sinks=[_snk("SilverEnvios", "tms_envios", SILVER)],
            transformations=[
                Transformation(name="RankByEnvio"),
                Transformation(name="Deduplicated"),
                Transformation(name="WithQualityFlags"),
            ],
            script=_ENVIOS_SCRIPT,
            folder=DataFlowFolder(name="logitrack/silver"),
        )
    )
    adf_client.data_flows.create_or_update(
        resource_group, adf_name, "df_silver_tms_envios", df_envios
    )
    print("  Created data flow: df_silver_tms_envios")

    df_activities.append(
        ExecuteDataFlowActivity(
            name="silver_tms_envios",
            data_flow=DataFlowReference(type="DataFlowReference", reference_name="df_silver_tms_envios"),
        )
    )

    # ── Passthrough data flows for the remaining 6 tables ─────────────────────
    passthrough_tables = [t for t in RAW_TABLES if t != "tms_envios"]

    for i, table in enumerate(passthrough_tables):
        df_name = f"df_silver_{table}"
        df = DataFlowResource(
            properties=MappingDataFlow(
                sources=[_src("BronzeSource", table, BRONZE)],
                sinks=[_snk("SilverSink", table, SILVER)],
                transformations=[Transformation(name="WithTimestamp")],
                script=_PASSTHROUGH_SCRIPT_TMPL,
                folder=DataFlowFolder(name="logitrack/silver"),
            )
        )
        adf_client.data_flows.create_or_update(resource_group, adf_name, df_name, df)
        print(f"  Created data flow: {df_name}")

        act = ExecuteDataFlowActivity(
            name=f"silver_{table}",
            data_flow=DataFlowReference(type="DataFlowReference", reference_name=df_name),
            # Run passthrough tables in parallel; tms_envios has no dependency
        )
        df_activities.append(act)

    # ── Silver pipeline ────────────────────────────────────────────────────────
    pipeline = PipelineResource(
        activities=df_activities,
        folder=PipelineFolder(name="logitrack"),
        description=(
            "Silver layer: deduplication, anomaly flagging and type enrichment. "
            "tms_envios: dedup on id_envio, flag_date_inversion, flag_weight_anomaly, dias_entrega. "
            "All other tables: passthrough with _silver_processed_at."
        ),
    )
    adf_client.pipelines.create_or_update(
        resource_group, adf_name, "pl_silver_transform", pipeline
    )
    print("  Created: pl_silver_transform")
