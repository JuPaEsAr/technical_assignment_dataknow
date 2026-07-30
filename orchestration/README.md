# Fase 4 — Orquestación y Evidencia de Ejecución

Evidencia del despliegue completo de la arquitectura Medallion en la nube, con capturas del portal Azure y el log oficial de ejecuciones exportado desde Azure Data Factory.

---

## Infraestructura desplegada

### Resource Group — `rg-logitrack-dev`

Vista general con los cuatro servicios que componen la plataforma LogiTrack.

![Resource Group](../docs/screenshots/ResourceGroup.png)

---

### Key Vault — `kv-lgt-dev-01`

Almacén de secretos que centraliza las credenciales de PostgreSQL y Storage Account. Ninguna contraseña está escrita en el código fuente.

![Key Vault](../docs/screenshots/KeyVault.png)

---

### PostgreSQL Flexible Server — `pg-logitrack-dev`

Servidor que aloja la base de datos `logitrack` con el schema `raw` — fuente de datos para el pipeline Bronze.

![PostgreSQL](../docs/screenshots/PostgreSQL.png)

---

### Storage Account — `stlogitrackdev27`

ADLS Gen2 con Hierarchical Namespace habilitado. Contiene los tres contenedores de la arquitectura Medallion.

![Storage Account](../docs/screenshots/StorageAccount.png)

---

## Pipelines ejecutados en ADF

### Monitor — Azure Data Factory

Ejecución exitosa de los tres pipelines en secuencia: Bronze → Silver → Gold.

![ADF Pipeline Monitor](../docs/screenshots/ADFMonitor.png)

---

## Resumen de ejecuciones

| Pipeline | Función | Último run | Duración | Estado |
|----------|---------|------------|----------|--------|
| `pl_bronze_ingestion` | Full-load PostgreSQL → ADLS bronze (7 tablas Parquet) | 2026-07-30 03:19 UTC | 71 s | Succeeded |
| `pl_silver_transform` | Dedup + anomaly flags + columnas derivadas (7 Data Flows) | 2026-07-30 03:21 UTC | 375 s | Succeeded |
| `pl_gold_aggregate` | 5 KPIs de negocio (5 Data Flows paralelos) | 2026-07-30 03:28 UTC | 363 s | Succeeded |

**Total de runs durante el desarrollo:** 21 runs · 13 exitosos · 8 fallidos (resueltos durante la sesión de desarrollo)

---

## Historial completo de runs

El archivo [`adf_pipeline_runs_logitrack.csv`](adf_pipeline_runs_logitrack.csv) contiene el log oficial exportado desde la API de Azure Data Factory con todos los runs del día de desarrollo, incluyendo runId, status, tiempos de inicio/fin, duración en ms y mensajes de error de los runs fallidos.

### Errores resueltos durante el desarrollo

| Error | Causa | Fix aplicado |
|-------|-------|-------------|
| `No value provided for Parameter 'layer'` | ADF Mapping Data Flows no resuelven parámetros de datasets en tiempo de ejecución | Creación de datasets concretos `ds_bronze_*`, `ds_silver_*`, `ds_gold_*` sin parámetros |
| `DF-DSL-001: token recognition error at '_'` | El DSL de ADF no acepta identificadores que comiencen con `_` | Renombrado: `_silver_processed_at` → `silver_processed_at`, `_gold_updated_at` → `gold_updated_at` |
| `DF-FN-0021: Function 'dateDiff' does not exist` | Las funciones de diferencia de fechas (`dateDiff`, `daysBetween`, `toEpochMilli`) no están disponibles en ADF Data Flow DSL | Uso de aritmética interna: `toInteger(toLong(date2) - toLong(date1))` |
| `DF-Executor-InvalidPath: /tms_envios.parquet not found` | ADF Mapping Data Flows escriben carpetas con part-files, no archivos únicos | Datasets Silver/Gold usan `folder_path` en lugar de `file_name` |
| `DF-EXPR-010: Column 'novedades_x_envio' unavailable` | ADF no permite referencias entre columnas dentro del mismo bloque `derive` | Script `df_gold_driver_score` dividido en tres steps: `CalcComponents → WithComponents → WithScore` |

---

## Contenido del Data Lake después de la ejecución

```
ADLS stlogitrackdev27
│
├── bronze/
│   ├── ope_conductores.parquet     500 conductores
│   ├── cli_remitentes.parquet      200 remitentes
│   ├── geo_zonas.parquet           300 zonas
│   ├── tms_envios.parquet          2 000 000 envíos + bronze_ingested_at
│   ├── gps_rutas.parquet           100 000 puntos GPS
│   ├── cal_destinatarios.parquet   300 000 destinatarios
│   └── dir_novedades.parquet       150 000 novedades
│
├── silver/
│   ├── tms_envios/                 Dedup + flag_date_inversion + flag_weight_anomaly + dias_entrega
│   ├── ope_conductores/
│   ├── cli_remitentes/
│   ├── geo_zonas/
│   ├── gps_rutas/
│   ├── cal_destinatarios/
│   └── dir_novedades/
│
└── gold/
    ├── kpi_delivery_rate/          Tasa de entrega por conductor/zona/tipo/remitente (diaria)
    ├── kpi_driver_score/           Score A/B/C/D por conductor
    ├── kpi_failure_patterns/       Fallos estructurales vs individuales por zona/horario
    ├── kpi_zone_delays/            Heatmap de retrasos por zona/hora/día de semana
    └── kpi_traceability/           Vista completa del envío para servicio al cliente
```
