# Infraestructura en la Nube — LogiTrack DEV

Este documento evidencia el despliegue de la infraestructura de Azure aprovisionada mediante Terraform para el proyecto **LogiTrack** (Escenario D), y la ejecución exitosa de los pipelines de la arquitectura Medallion (Bronze → Silver → Gold) en Azure Data Factory.

---

## Recursos aprovisionados

| Recurso | Nombre | Tipo | Región |
|---|---|---|---|
| Resource Group | `rg-logitrack-dev` | Contenedor lógico | Central US |
| Key Vault | `kv-lgt-dev-01` | Gestión de secretos | Central US |
| PostgreSQL Flexible Server | `pg-logitrack-dev` | Base de datos relacional | Central US |
| Storage Account (ADLS Gen2) | `stlogitrackdev27` | Data Lake (Bronze/Silver/Gold) | Central US |
| Azure Data Factory | `adf-logitrack-dev` | Orquestación ETL | Central US |

---

## Resource Group

Vista general del grupo de recursos `rg-logitrack-dev` con todos los servicios desplegados.

![Resource Group](../docs/screenshots/ResourceGroup.png)

---

## Key Vault

Almacén de secretos `kv-lgt-dev-01` utilizado para gestionar credenciales de PostgreSQL y la clave de cuenta del Storage Account de forma segura.

> **Nota:** El vault anterior (`kv-logitrack-dev27`) quedó en estado de eliminación temporal con protección de purga activa hasta el 2026-10-27. Se creó `kv-lgt-dev-01` como reemplazo.

![Key Vault](../docs/screenshots/KeyVault.png)

---

## PostgreSQL Flexible Server

Servidor `pg-logitrack-dev` que aloja la base de datos `logitrack` con el esquema `raw`, donde residen las 7 tablas de origen cargadas desde la generación de datos sintéticos (2 551 050 filas en total).

![PostgreSQL](../docs/screenshots/PostgreSQL.png)

---

## Storage Account — ADLS Gen2

Cuenta `stlogitrackdev27` con Hierarchical Namespace habilitado, organizada en tres contenedores que implementan la arquitectura Medallion:

- **`bronze`** — Copia raw desde PostgreSQL en formato Parquet (sin transformaciones)
- **`silver`** — Deduplicación, banderas de anomalías y columnas derivadas
- **`gold`** — 5 KPIs de negocio agregados listos para consumo analítico

![Storage Account](../docs/screenshots/StorageAccount.png)

---

## Azure Data Factory — Ejecución de Pipelines

Monitor de ADF mostrando la ejecución exitosa de los tres pipelines de la arquitectura Medallion.

| Pipeline | Descripción | Duración (último run) | Estado |
|---|---|---|---|
| `pl_bronze_ingestion` | Full-load de 7 tablas PostgreSQL → Parquet en bronze | ~71 s | Succeeded |
| `pl_silver_transform` | Dedup en `tms_envios` + flags de anomalías + timestamp en todas las tablas | ~375 s | Succeeded |
| `pl_gold_aggregate` | 5 Mapping Data Flows con KPIs de negocio | ~363 s | Succeeded |

![ADF Pipeline Monitor](../docs/screenshots/ADFMonitor.png)

---

## Arquitectura de datos

```
PostgreSQL (raw)
      │
      │  pl_bronze_ingestion
      │  CopyActivity × 7 tablas
      ▼
 ADLS bronze/
  ├── ope_conductores.parquet
  ├── cli_remitentes.parquet
  ├── geo_zonas.parquet
  ├── tms_envios.parquet
  ├── gps_rutas.parquet
  ├── cal_destinatarios.parquet
  └── dir_novedades.parquet
      │
      │  pl_silver_transform
      │  Mapping Data Flow × 7
      ▼
 ADLS silver/
  ├── tms_envios/        ← dedup + flag_date_inversion + flag_weight_anomaly + dias_entrega
  └── <otras 6 tablas>/  ← passthrough + silver_processed_at
      │
      │  pl_gold_aggregate
      │  Mapping Data Flow × 5
      ▼
 ADLS gold/
  ├── kpi_delivery_rate/      Tasa de entrega por conductor/zona/tipo/remitente
  ├── kpi_driver_score/       Score multidimensional del conductor (5 variables)
  ├── kpi_failure_patterns/   Patrones de fallo estructural vs conductor
  ├── kpi_zone_delays/        Heatmap de retrasos por zona/hora/día
  └── kpi_traceability/       Vista completa de trazabilidad del envío
```

---

## Aprovisionamiento IaC

Toda la infraestructura fue creada y gestionada con **Terraform** (provider `azurerm` v4.0):

```bash
cd infra/
terraform init
terraform plan -var-file="environments/dev.tfvars"
terraform apply -var-file="environments/dev.tfvars"
```

Los módulos de Terraform están organizados en:

```
infra/
├── environments/
│   └── dev.tfvars          # Variables: location=centralus, resource names
├── modules/
│   ├── datafactory/        # ADF + linked services (PostgreSQL, ADLS)
│   ├── keyvault/           # Key Vault + secretos
│   ├── postgresql/         # Flexible Server + base de datos + schema
│   └── storage/            # ADLS Gen2 + contenedores bronze/silver/gold
└── main.tf
```
