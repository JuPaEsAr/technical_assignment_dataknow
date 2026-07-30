"""
gold.py — ADF Mapping Data Flows + pipeline for the Gold layer (5 business KPIs).

KPI 1  kpi_delivery_rate       Tasa de entrega por conductor/zona/tipo_paquete/remitente (diaria)
KPI 2  kpi_driver_score        Score multidimensional del conductor (5 variables → bono productividad)
KPI 3  kpi_failure_patterns    Patrones de fallo: causa × horario × zona → fallo estructural vs conductor
KPI 4  kpi_zone_delays         Zonas con más retrasos vs tiempo comprometido (tráfico histórico por hora/día)
KPI 5  kpi_traceability        Vista completa de trazabilidad de cada envío (para servicio al cliente)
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
    PipelineFolder,
)
from config import SILVER, GOLD


def _ds_ref(name: str) -> DatasetReference:
    # Concrete datasets (no parameters) — required by ADF Mapping Data Flows
    return DatasetReference(type="DatasetReference", reference_name=name)


def _src(alias: str, table: str) -> DataFlowSource:
    return DataFlowSource(
        name=alias,
        dataset=_ds_ref(f"ds_{SILVER}_{table}"),
    )


def _snk(alias: str, kpi_name: str) -> DataFlowSink:
    return DataFlowSink(
        name=alias,
        dataset=_ds_ref(f"ds_gold_{kpi_name}"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# KPI 1 — Tasa de entrega por conductor / zona / tipo_paquete / remitente
# ─────────────────────────────────────────────────────────────────────────────
_SCRIPT_DELIVERY_RATE = """\
source(output(
        id_envio as string, id_conductor as string, id_remitente as string,
        id_zona as string, fec_recepcion as date, fec_entrega_prometida as date,
        fec_entrega_real as date, estado_envio as string, tipo_paquete as string,
        dias_entrega as integer, intentos_entrega as integer,
        flag_date_inversion as boolean, flag_weight_anomaly as boolean
    ), allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcEnvios
source(output(id_zona as string, nombre_zona as string, ciudad as string,
        departamento as string), allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcZonas
source(output(id_conductor as string, nombre as string, apellido as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcConductores
source(output(id_remitente as string, razon_social as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcRemitentes
SrcEnvios, SrcZonas join(SrcEnvios@id_zona == SrcZonas@id_zona,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinZonas
JoinZonas, SrcConductores join(JoinZonas@id_conductor == SrcConductores@id_conductor,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinConductores
JoinConductores, SrcRemitentes join(JoinConductores@id_remitente == SrcRemitentes@id_remitente,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinRemitentes
JoinRemitentes derive(
        fecha_dia = toDate(fec_recepcion),
        nombre_conductor = concat(nombre, ' ', apellido)
    ) ~> WithDateAndName
WithDateAndName aggregate(groupBy(
        fecha_dia,
        id_conductor,
        nombre_conductor,
        id_zona = JoinZonas@id_zona,
        nombre_zona,
        ciudad,
        departamento,
        tipo_paquete,
        id_remitente = JoinConductores@id_remitente,
        razon_social_remitente = razon_social
    ),
    total_envios = count(),
    entregados = countIf(estado_envio == 'Entregado'),
    no_entregados = countIf(estado_envio == 'No_Entregado'),
    devueltos = countIf(estado_envio == 'Devuelto_Remitente'),
    tasa_entrega_pct = round(toDouble(countIf(estado_envio == 'Entregado')) / toDouble(count()) * 100, 2),
    incumplimientos_sla = countIf(!isNull(fec_entrega_prometida) && !isNull(fec_entrega_real) && fec_entrega_real > fec_entrega_prometida),
    avg_dias_entrega = round(avg(toDouble(dias_entrega)), 2),
    avg_intentos = round(avg(toDouble(intentos_entrega)), 2)) ~> AggDelivery
AggDelivery derive(gold_updated_at = currentTimestamp()) ~> WithTimestamp
WithTimestamp sink(allowSchemaDrift: true, validateSchema: false,
    format: 'parquet', skipDuplicateMapInputs: true,
    skipDuplicateMapOutputs: true) ~> SinkDeliveryRate\
"""

# ─────────────────────────────────────────────────────────────────────────────
# KPI 2 — Score multidimensional del conductor (5 variables)
# Variables: tasa_entrega(35%) + sla_cumplimiento(25%) + eficiencia_intentos(20%)
#            + tasa_incidentes_inv(10%) + velocidad_entrega(10%)
# ─────────────────────────────────────────────────────────────────────────────
_SCRIPT_DRIVER_SCORE = """\
source(output(
        id_envio as string, id_conductor as string,
        fec_recepcion as date, fec_entrega_prometida as date,
        fec_entrega_real as date, estado_envio as string,
        dias_entrega as integer, intentos_entrega as integer
    ), allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcEnvios
source(output(id_conductor as string, nombre as string, apellido as string,
        tipo_licencia as string, ciudad_base as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcConductores
source(output(id_envio as string, id_conductor as string, tipo_novedad as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcNovedades
SrcEnvios aggregate(groupBy(id_conductor),
    total_asignados = count(),
    entregados = countIf(estado_envio == 'Entregado'),
    tasa_entrega = toDouble(countIf(estado_envio == 'Entregado')) / toDouble(count()),
    sla_ok = toDouble(countIf(
        isNull(fec_entrega_prometida) || isNull(fec_entrega_real) ||
        fec_entrega_real <= fec_entrega_prometida
    )) / toDouble(count()),
    avg_intentos = avg(toDouble(intentos_entrega)),
    avg_dias = avg(toDouble(dias_entrega))) ~> AggEnvios
SrcNovedades aggregate(groupBy(id_conductor),
    total_novedades = count()) ~> AggNovedades
AggEnvios, AggNovedades join(AggEnvios@id_conductor == AggNovedades@id_conductor,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinNovedades
JoinNovedades, SrcConductores join(JoinNovedades@id_conductor == SrcConductores@id_conductor,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinInfo
JoinInfo derive(
        nombre_conductor = concat(nombre, ' ', apellido),
        novedades_x_envio = case(total_asignados > 0 && !isNull(total_novedades),
            toDouble(total_novedades) / toDouble(total_asignados), 0.0),
        v1_tasa_entrega   = tasa_entrega * 35,
        v2_sla            = sla_ok * 25,
        v3_intentos       = case(avg_intentos > 0, (1.0 / avg_intentos) * 20, 20.0),
        v5_velocidad      = case(avg_dias > 0,
            (1.0 / toDouble(least(avg_dias, 10.0))) * 100, 10.0)
    ) ~> CalcComponents
CalcComponents derive(
        v4_novedades = (1.0 - toDouble(least(novedades_x_envio, 1.0))) * 10
    ) ~> WithComponents
WithComponents derive(
        score_total = round(v1_tasa_entrega + v2_sla + v3_intentos + v4_novedades + v5_velocidad, 2),
        categoria_score = case(
            v1_tasa_entrega + v2_sla + v3_intentos + v4_novedades + v5_velocidad >= 85, 'A - Excelente',
            v1_tasa_entrega + v2_sla + v3_intentos + v4_novedades + v5_velocidad >= 70, 'B - Bueno',
            v1_tasa_entrega + v2_sla + v3_intentos + v4_novedades + v5_velocidad >= 55, 'C - Regular',
            'D - Bajo rendimiento'
        ),
        gold_updated_at = currentTimestamp()
    ) ~> WithScore
WithScore sink(allowSchemaDrift: true, validateSchema: false,
    format: 'parquet', skipDuplicateMapInputs: true,
    skipDuplicateMapOutputs: true) ~> SinkDriverScore\
"""

# ─────────────────────────────────────────────────────────────────────────────
# KPI 3 — Patrones de fallo: causa × horario × zona
# ─────────────────────────────────────────────────────────────────────────────
_SCRIPT_FAILURE_PATTERNS = """\
source(output(
        id_envio as string, id_zona as string, id_conductor as string,
        fec_recepcion as date, fec_entrega_real as date,
        estado_envio as string, intentos_entrega as integer
    ), allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcEnvios
source(output(id_envio as string, tipo_novedad as string, descripcion as string,
        fec_novedad as timestamp, id_conductor as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcNovedades
source(output(id_zona as string, nombre_zona as string, ciudad as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcZonas
SrcEnvios filter(estado_envio == 'No_Entregado' || estado_envio == 'Devuelto_Remitente') ~> FallidosOnly
FallidosOnly, SrcNovedades join(FallidosOnly@id_envio == SrcNovedades@id_envio,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinNovedades
JoinNovedades, SrcZonas join(JoinNovedades@id_zona == SrcZonas@id_zona,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinZonas
JoinZonas derive(
        hora_intento   = case(!isNull(fec_novedad), hour(fec_novedad), toInteger(null())),
        franja_horaria = case(
            hour(fec_novedad) >= 6  && hour(fec_novedad) < 12, 'Mañana (6-12)',
            hour(fec_novedad) >= 12 && hour(fec_novedad) < 17, 'Tarde (12-17)',
            hour(fec_novedad) >= 17 && hour(fec_novedad) < 21, 'Noche (17-21)',
            'Madrugada (21-6)'
        ),
        dia_semana = dayOfWeek(fec_recepcion)
    ) ~> WithTimeVars
WithTimeVars aggregate(groupBy(
        id_zona = JoinNovedades@id_zona,
        nombre_zona,
        ciudad,
        tipo_novedad,
        franja_horaria,
        dia_semana,
        id_conductor = JoinNovedades@id_conductor
    ),
    total_fallos = count(),
    fallos_con_novedad = countIf(!isNull(tipo_novedad)),
    avg_intentos_fallo = avg(toDouble(intentos_entrega))) ~> AggPatterns
AggPatterns aggregate(groupBy(
        id_zona,
        nombre_zona,
        ciudad,
        tipo_novedad,
        franja_horaria,
        dia_semana
    ),
    total_fallos = sum(total_fallos),
    conductores_involucrados = countDistinct(id_conductor),
    avg_intentos_fallo = round(avg(avg_intentos_fallo), 2),
    es_fallo_estructural = case(countDistinct(id_conductor) >= 3, true(), false())
    ) ~> ClassifyFaults
ClassifyFaults derive(gold_updated_at = currentTimestamp()) ~> WithTimestamp
WithTimestamp sink(allowSchemaDrift: true, validateSchema: false,
    format: 'parquet', skipDuplicateMapInputs: true,
    skipDuplicateMapOutputs: true) ~> SinkFailurePatterns\
"""

# ─────────────────────────────────────────────────────────────────────────────
# KPI 4 — Zonas con más retrasos vs tiempo comprometido (tráfico por hora/día)
# ─────────────────────────────────────────────────────────────────────────────
_SCRIPT_ZONE_DELAYS = """\
source(output(
        id_envio as string, id_zona as string,
        fec_recepcion as date, fec_entrega_prometida as date,
        fec_entrega_real as date, estado_envio as string,
        dias_entrega as integer
    ), allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcEnvios
source(output(id_zona as string, nombre_zona as string, ciudad as string,
        departamento as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcZonas
source(output(id_envio as string, timestamp_punto as timestamp,
        velocidad_kmh as double),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcGPS
SrcEnvios, SrcZonas join(SrcEnvios@id_zona == SrcZonas@id_zona,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinZonas
JoinZonas derive(
        dias_retraso = case(
            !isNull(fec_entrega_prometida) && !isNull(fec_entrega_real) && fec_entrega_real > fec_entrega_prometida,
            toInteger(toLong(fec_entrega_real) - toLong(fec_entrega_prometida)), 0
        ),
        con_retraso  = !isNull(fec_entrega_prometida) && !isNull(fec_entrega_real) && fec_entrega_real > fec_entrega_prometida,
        dia_semana   = dayOfWeek(fec_recepcion),
        hora_recepcion = hour(toTimestamp(toString(fec_recepcion), 'yyyy-MM-dd'))
    ) ~> WithDelayVars
SrcGPS aggregate(groupBy(id_envio),
    avg_velocidad_kmh = avg(velocidad_kmh)) ~> AvgSpeed
WithDelayVars, AvgSpeed join(WithDelayVars@id_envio == AvgSpeed@id_envio,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinSpeed
JoinSpeed aggregate(groupBy(
        id_zona = JoinZonas@id_zona,
        nombre_zona,
        ciudad,
        departamento,
        dia_semana,
        hora_recepcion
    ),
    total_envios     = count(),
    con_retraso      = countIf(con_retraso),
    tasa_retraso_pct = round(toDouble(countIf(con_retraso)) / toDouble(count()) * 100, 2),
    avg_dias_retraso = round(avg(toDouble(dias_retraso)), 2),
    max_dias_retraso = max(dias_retraso),
    avg_velocidad_zona = round(avg(avg_velocidad_kmh), 2)) ~> AggDelays
AggDelays derive(gold_updated_at = currentTimestamp()) ~> WithTimestamp
WithTimestamp sink(allowSchemaDrift: true, validateSchema: false,
    format: 'parquet', skipDuplicateMapInputs: true,
    skipDuplicateMapOutputs: true) ~> SinkZoneDelays\
"""

# ─────────────────────────────────────────────────────────────────────────────
# KPI 5 — Trazabilidad completa del envío (para servicio al cliente)
# ─────────────────────────────────────────────────────────────────────────────
_SCRIPT_TRACEABILITY = """\
source(output(
        id_envio as string, id_conductor as string, id_remitente as string,
        id_destinatario as string, id_zona as string,
        fec_recepcion as date, fec_entrega_prometida as date,
        fec_entrega_real as date, estado_envio as string,
        tipo_paquete as string, peso_kg as double, valor_declarado as double,
        nombre_receptor as string, intentos_entrega as integer,
        dias_entrega as integer,
        flag_date_inversion as boolean, flag_weight_anomaly as boolean
    ), allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcEnvios
source(output(id_conductor as string, nombre as string, apellido as string,
        telefono as string, ciudad_base as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcConductores
source(output(id_remitente as string, razon_social as string,
        ciudad_origen as string, telefono as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcRemitentes
source(output(id_destinatario as string, nombre_destinatario as string,
        direccion as string, ciudad as string, telefono as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcDestinatarios
source(output(id_zona as string, nombre_zona as string, ciudad as string),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcZonas
source(output(id_envio as string, tipo_novedad as string, descripcion as string,
        fec_novedad as timestamp),
    allowSchemaDrift: true, validateSchema: false,
    ignoreNoFilesFound: false, format: 'parquet') ~> SrcNovedades
SrcEnvios, SrcConductores join(SrcEnvios@id_conductor == SrcConductores@id_conductor,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinConductor
JoinConductor, SrcRemitentes join(JoinConductor@id_remitente == SrcRemitentes@id_remitente,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinRemitente
JoinRemitente, SrcDestinatarios join(JoinRemitente@id_destinatario == SrcDestinatarios@id_destinatario,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinDestinatario
JoinDestinatario, SrcZonas join(JoinDestinatario@id_zona == SrcZonas@id_zona,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinZona
JoinZona, SrcNovedades join(JoinZona@id_envio == SrcNovedades@id_envio,
    joinType:'left', matchType:'exact', ignoreSpaces: false,
    broadcast: 'auto') ~> JoinNovedad
JoinNovedad derive(
        conductor_full   = concat(nombre, ' ', apellido),
        sla_cumplido     = isNull(fec_entrega_prometida) || isNull(fec_entrega_real) || fec_entrega_real <= fec_entrega_prometida,
        tiene_anomalia   = flag_date_inversion || flag_weight_anomaly,
        gold_updated_at = currentTimestamp()
    ) ~> Enriched
Enriched select(mapColumn(
        id_envio,
        estado_envio,
        tipo_paquete,
        peso_kg,
        valor_declarado,
        fec_recepcion,
        fec_entrega_prometida,
        fec_entrega_real,
        dias_entrega,
        intentos_entrega,
        sla_cumplido,
        nombre_receptor,
        tiene_anomalia,
        flag_date_inversion,
        flag_weight_anomaly,
        conductor_full,
        conductor_telefono    = SrcConductores@telefono,
        conductor_ciudad_base = ciudad_base,
        remitente             = razon_social,
        ciudad_origen,
        remitente_telefono    = SrcRemitentes@telefono,
        destinatario          = nombre_destinatario,
        dir_entrega           = direccion,
        ciudad_entrega        = SrcDestinatarios@ciudad,
        destinatario_telefono = SrcDestinatarios@telefono,
        zona                  = nombre_zona,
        ciudad_zona           = SrcZonas@ciudad,
        tipo_novedad,
        descripcion_novedad   = descripcion,
        fec_novedad,
        gold_updated_at
    ), skipDuplicateMapInputs: true, skipDuplicateMapOutputs: true) ~> Selected
Selected sink(allowSchemaDrift: true, validateSchema: false,
    format: 'parquet', skipDuplicateMapInputs: true,
    skipDuplicateMapOutputs: true) ~> SinkTraceability\
"""


# ─────────────────────────────────────────────────────────────────────────────
# Registry: one entry per KPI
# ─────────────────────────────────────────────────────────────────────────────
_KPI_REGISTRY = [
    {
        "df_name":   "df_gold_delivery_rate",
        "kpi_file":  "kpi_delivery_rate",
        "act_name":  "gold_delivery_rate",
        "script":    _SCRIPT_DELIVERY_RATE,
        "sources": [
            ("SrcEnvios",      "tms_envios"),
            ("SrcZonas",       "geo_zonas"),
            ("SrcConductores", "ope_conductores"),
            ("SrcRemitentes",  "cli_remitentes"),
        ],
        "sinks":     [("SinkDeliveryRate", "kpi_delivery_rate")],
        "transforms": ["JoinZonas","JoinConductores","JoinRemitentes","WithDateAndName","AggDelivery","WithTimestamp"],
    },
    {
        "df_name":   "df_gold_driver_score",
        "kpi_file":  "kpi_driver_score",
        "act_name":  "gold_driver_score",
        "script":    _SCRIPT_DRIVER_SCORE,
        "sources": [
            ("SrcEnvios",      "tms_envios"),
            ("SrcConductores", "ope_conductores"),
            ("SrcNovedades",   "dir_novedades"),
        ],
        "sinks":     [("SinkDriverScore", "kpi_driver_score")],
        "transforms": ["AggEnvios","AggNovedades","JoinNovedades","JoinInfo","CalcComponents","WithComponents","WithScore"],
    },
    {
        "df_name":   "df_gold_failure_patterns",
        "kpi_file":  "kpi_failure_patterns",
        "act_name":  "gold_failure_patterns",
        "script":    _SCRIPT_FAILURE_PATTERNS,
        "sources": [
            ("SrcEnvios",    "tms_envios"),
            ("SrcNovedades", "dir_novedades"),
            ("SrcZonas",     "geo_zonas"),
        ],
        "sinks":     [("SinkFailurePatterns", "kpi_failure_patterns")],
        "transforms": ["FallidosOnly","JoinNovedades","JoinZonas","WithTimeVars","AggPatterns","ClassifyFaults","WithTimestamp"],
    },
    {
        "df_name":   "df_gold_zone_delays",
        "kpi_file":  "kpi_zone_delays",
        "act_name":  "gold_zone_delays",
        "script":    _SCRIPT_ZONE_DELAYS,
        "sources": [
            ("SrcEnvios", "tms_envios"),
            ("SrcZonas",  "geo_zonas"),
            ("SrcGPS",    "gps_rutas"),
        ],
        "sinks":     [("SinkZoneDelays", "kpi_zone_delays")],
        "transforms": ["JoinZonas","WithDelayVars","AvgSpeed","JoinSpeed","AggDelays","WithTimestamp"],
    },
    {
        "df_name":   "df_gold_traceability",
        "kpi_file":  "kpi_traceability",
        "act_name":  "gold_traceability",
        "script":    _SCRIPT_TRACEABILITY,
        "sources": [
            ("SrcEnvios",        "tms_envios"),
            ("SrcConductores",   "ope_conductores"),
            ("SrcRemitentes",    "cli_remitentes"),
            ("SrcDestinatarios", "cal_destinatarios"),
            ("SrcZonas",         "geo_zonas"),
            ("SrcNovedades",     "dir_novedades"),
        ],
        "sinks":     [("SinkTraceability", "kpi_traceability")],
        "transforms": ["JoinConductor","JoinRemitente","JoinDestinatario","JoinZona","JoinNovedad","Enriched","Selected"],
    },
]


def create_gold_pipeline(adf_client, resource_group: str, adf_name: str) -> None:
    activities = []

    for kpi in _KPI_REGISTRY:
        sources = [_src(alias, table) for alias, table in kpi["sources"]]
        sinks   = [_snk(alias, kpi_file) for alias, kpi_file in kpi["sinks"]]
        transforms = [Transformation(name=t) for t in kpi["transforms"]]

        df = DataFlowResource(
            properties=MappingDataFlow(
                sources=sources,
                sinks=sinks,
                transformations=transforms,
                script=kpi["script"],
                folder=DataFlowFolder(name="logitrack/gold"),
            )
        )
        adf_client.data_flows.create_or_update(
            resource_group, adf_name, kpi["df_name"], df
        )
        print(f"  Created data flow: {kpi['df_name']}")

        activities.append(
            ExecuteDataFlowActivity(
                name=kpi["act_name"],
                data_flow=DataFlowReference(type="DataFlowReference", reference_name=kpi["df_name"]),
            )
        )

    pipeline = PipelineResource(
        activities=activities,
        folder=PipelineFolder(name="logitrack"),
        description=(
            "Gold layer — 5 business KPIs: "
            "delivery rate by conductor/zona/tipo/remitente, "
            "multi-dimensional driver score, "
            "failure pattern analysis (structural vs conductor), "
            "zone delay heatmap by hour/day, "
            "full shipment traceability."
        ),
    )
    adf_client.pipelines.create_or_update(
        resource_group, adf_name, "pl_gold_aggregate", pipeline
    )
    print("  Created: pl_gold_aggregate")
