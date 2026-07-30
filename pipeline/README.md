# Fase 3 — Pipeline Medallion (Bronze → Silver → Gold)

Implementación de la arquitectura Medallion en **Azure Data Factory** usando el SDK de Python (`azure-mgmt-datafactory` v6.0.0). El pipeline se define y despliega programáticamente desde un contenedor Docker, sin edición manual en el portal de ADF.

---

## Arquitectura de capas

```
PostgreSQL raw schema
        │
        │  pl_bronze_ingestion
        │  CopyActivity × 7 (paralelo)
        │  Fuente: AzurePostgreSqlSource (query con NOW())
        │  Sink:   ParquetSink → archivo único
        ▼
ADLS  bronze/
  ope_conductores.parquet
  cli_remitentes.parquet
  geo_zonas.parquet
  tms_envios.parquet
  gps_rutas.parquet
  cal_destinatarios.parquet
  dir_novedades.parquet
        │
        │  pl_silver_transform
        │  Mapping Data Flow × 7 (paralelo)
        ▼
ADLS  silver/
  tms_envios/              ← Dedup + flag_date_inversion + flag_weight_anomaly + dias_entrega
  ope_conductores/         ← Passthrough + silver_processed_at
  cli_remitentes/
  geo_zonas/
  gps_rutas/
  cal_destinatarios/
  dir_novedades/
        │
        │  pl_gold_aggregate
        │  Mapping Data Flow × 5 (paralelo)
        ▼
ADLS  gold/
  kpi_delivery_rate/       Tasa de entrega por conductor/zona/tipo/remitente
  kpi_driver_score/        Score multidimensional del conductor (5 variables)
  kpi_failure_patterns/    Patrones de fallo estructural vs conductor
  kpi_zone_delays/         Heatmap de retrasos por zona/hora/día
  kpi_traceability/        Vista completa de trazabilidad del envío
```

---

## Archivos

```
pipeline/
├── config.py       # Constantes: IDs de ADF, nombres de tablas y capas
├── datasets.py     # Creación de datasets ADF (PostgreSQL source + ADLS Parquet)
├── bronze.py       # Pipeline pl_bronze_ingestion (7 CopyActivities)
├── silver.py       # 7 Mapping Data Flows + pl_silver_transform
├── gold.py         # 5 Mapping Data Flows + pl_gold_aggregate (KPIs)
├── run.py          # Entry point: --setup crea recursos, --trigger ejecuta pipelines
├── requirements.txt
└── Dockerfile      # python:3.11-slim + Azure CLI + azure-mgmt-datafactory
```

---

## Capa Bronze — `pl_bronze_ingestion`

Copia full-load de las 7 tablas del schema `raw` de PostgreSQL hacia el contenedor `bronze` de ADLS en formato Parquet (Snappy).

- Las 7 actividades corren **en paralelo** (sin dependencias entre ellas)
- Se agrega la columna `bronze_ingested_at` directamente en el SQL de origen:
  ```sql
  SELECT *, NOW() AS bronze_ingested_at FROM raw.<tabla>
  ```
- Duración última ejecución: **~71 s**

---

## Capa Silver — `pl_silver_transform`

7 Mapping Data Flows que leen de `bronze/` y escriben en `silver/` con las siguientes transformaciones:

### `tms_envios` (tabla de hechos — transformación completa)

| Transformación | Descripción |
|----------------|-------------|
| Window dedup | `rowNumber()` sobre `id_envio` ordenado por `fec_recepcion` → conserva el registro más antiguo |
| `flag_date_inversion` | `fec_entrega_real < fec_recepcion` → detecta **ANOMALY-2** |
| `flag_weight_anomaly` | `peso_kg <= 0 OR peso_kg > 500` → detecta **ANOMALY-3** |
| `dias_entrega` | `toLong(fec_entrega_real) - toLong(fec_recepcion)` (días entre fechas vía representación interna Spark) |
| `silver_processed_at` | Timestamp de procesamiento |

### Otras 6 tablas (passthrough)

Solo agregan `silver_processed_at = currentTimestamp()`.

- Duración última ejecución: **~375 s**

---

## Capa Gold — `pl_gold_aggregate`

5 Mapping Data Flows que consolidan datos de Silver en KPIs de negocio. Todas las actividades corren en paralelo.

| Data Flow | KPI | Joins | Salida |
|-----------|-----|-------|--------|
| `df_gold_delivery_rate` | Tasa de entrega diaria por conductor/zona/tipo/remitente | tms_envios + geo_zonas + ope_conductores + cli_remitentes | Agregado por fecha_dia |
| `df_gold_driver_score` | Score multidimensional 0-100 del conductor | tms_envios + ope_conductores + dir_novedades | Un registro por conductor |
| `df_gold_failure_patterns` | Fallos por zona/causa/franja horaria, clasifica `es_fallo_estructural` (≥ 3 conductores) | tms_envios + dir_novedades + geo_zonas | Agrupado por zona/tipo_novedad/franja |
| `df_gold_zone_delays` | Retrasos vs SLA por zona/hora/día de semana, incluye velocidad GPS | tms_envios + geo_zonas + gps_rutas | Agrupado por zona/dia_semana/hora |
| `df_gold_traceability` | Vista completa del envío (cliente, conductor, destinatario, novedad) | 6 tablas silver | Un registro por envío+novedad |

### Fórmula del Driver Score

```
score = round(
    tasa_entrega   × 35  +   # % entregas completadas
    sla_cumplido   × 25  +   # % entregas a tiempo
    (1/avg_intentos) × 20 +  # eficiencia por intento
    (1 - novedades/envio) × 10 +  # tasa de incidencias
    (1/min(avg_dias,10)) × 100 × 10  # velocidad de entrega
, 2)

categoría: A (≥85) · B (≥70) · C (≥55) · D (<55)
```

- Duración última ejecución: **~363 s**

---

## Datasets

ADF requiere **datasets concretos** (sin parámetros) para Mapping Data Flows — los datasets parametrizados solo funcionan con Copy Activities:

| Dataset | Tipo | Uso |
|---------|------|-----|
| `ds_postgresql_source` | AzurePostgreSqlTableDataset (param: tableName, schemaName) | Bronze CopyActivity source |
| `ds_adls_parquet` | ParquetDataset (param: layer, fileName) | Bronze CopyActivity sink |
| `ds_bronze_<tabla>` × 7 | ParquetDataset, `file_name=tabla.parquet` | Silver Data Flow source |
| `ds_silver_<tabla>` × 7 | ParquetDataset, `folder_path=tabla` | Silver Data Flow sink / Gold Data Flow source |
| `ds_gold_<kpi>` × 5 | ParquetDataset, `folder_path=kpi` | Gold Data Flow sink |

---

## Ejecución

### Prerrequisitos

- Docker Desktop
- Azure CLI (`az login`)
- Infraestructura desplegada (Fase 2)

### Obtener token de acceso (Windows PowerShell)

```powershell
$env:AZURE_ACCESS_TOKEN = az account get-access-token --query accessToken -o tsv
```

### Crear recursos ADF y ejecutar los tres pipelines

```powershell
docker compose run --rm `
  -e AZURE_SUBSCRIPTION_ID=<subscription-id> `
  -e "AZURE_ACCESS_TOKEN=$env:AZURE_ACCESS_TOKEN" `
  pipeline --setup --trigger
```

| Flag | Descripción |
|------|-------------|
| `--setup` | Crea/actualiza todos los datasets, data flows y pipelines en ADF |
| `--trigger` | Ejecuta `pl_bronze_ingestion` → `pl_silver_transform` → `pl_gold_aggregate` en secuencia y espera el resultado de cada uno |

### Solo crear recursos (sin ejecutar)

```powershell
docker compose run --rm -e ... pipeline --setup
```

### Solo ejecutar (recursos ya creados)

```powershell
docker compose run --rm -e ... pipeline --trigger
```

---

## Variables de entorno

| Variable | Descripción | Default |
|----------|-------------|---------|
| `AZURE_SUBSCRIPTION_ID` | ID de la suscripción Azure | — (requerido) |
| `AZURE_ACCESS_TOKEN` | Bearer token obtenido con `az account get-access-token` | — (requerido) |
| `AZURE_RESOURCE_GROUP` | Nombre del resource group | `rg-logitrack-dev` |
| `ADF_NAME` | Nombre del Azure Data Factory | `adf-logitrack-dev` |
| `AZURE_STORAGE_ACCOUNT_NAME` | Nombre del Storage Account | `stlogitrackdev27` |
| `AZURE_LOCATION` | Región Azure | `centralus` |

---

## Notas técnicas

| Problema encontrado | Solución |
|---------------------|----------|
| `azure-mgmt-datafactory` v6 requiere `type=` explícito en todas las referencias | `LinkedServiceReference(type="LinkedServiceReference", ...)`, `DatasetReference(type="DatasetReference", ...)`, `DataFlowReference(type="DataFlowReference", ...)` |
| ADF DSL no acepta identificadores con `_` al inicio | Columnas renombradas: `silver_processed_at`, `gold_updated_at` |
| `dateDiff`, `daysBetween`, `toEpochMilli` no existen en ADF Data Flow DSL | `toInteger(toLong(date2) - toLong(date1))` — fechas almacenadas internamente como días desde epoch en Spark |
| Data Flows escriben carpetas con part-files, no archivos únicos | Datasets Gold/Silver usan `folder_path` en lugar de `file_name` |
| Referencias entre columnas dentro del mismo bloque `derive` no están permitidas | Script `df_gold_driver_score` dividido en tres pasos: `CalcComponents → WithComponents → WithScore` |
| `AzureCliCredential` no funciona en contenedor Linux con caché de tokens de Windows | Patrón `_StaticTokenCredential`: token obtenido en el host Windows y pasado como variable de entorno |
