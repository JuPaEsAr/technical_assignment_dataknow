# LogiTrack — Technical Assignment DataKnow

Solución completa de ingeniería de datos para **LogiTrack**, empresa de logística y mensajería (Escenario D). El proyecto abarca generación de datos sintéticos, aprovisionamiento de infraestructura cloud con IaC, y una arquitectura Medallion (Bronze → Silver → Gold) implementada en Azure Data Factory.

---

## Contexto del problema

LogiTrack gestiona millones de envíos diarios y necesita una plataforma de datos que permita:

- Consolidar información operacional dispersa (conductores, rutas GPS, novedades, destinatarios)
- Detectar anomalías en los datos de origen (duplicados, inversiones de fecha, pesos inválidos)
- Calcular KPIs de negocio para optimización de flotas y servicio al cliente

---

## Arquitectura general

```
┌─────────────────────────────────────────────────────────────────┐
│                        LOCAL (Docker)                           │
│                                                                 │
│   data-generation/          docker-compose.yml                  │
│   Python + Faker  ──────►  PostgreSQL (raw schema)              │
│   2 551 050 filas                                               │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              │  Azure Data Factory
                              │  pl_bronze_ingestion (CopyActivity)
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    AZURE (Terraform IaC)                        │
│                                                                 │
│  ADLS Gen2 ── bronze/   ◄── 7 tablas Parquet, ~71 s            │
│               silver/   ◄── Dedup + anomaly flags, ~375 s      │
│               gold/     ◄── 5 KPIs de negocio, ~363 s          │
│                                                                 │
│  PostgreSQL Flexible Server  ·  Key Vault  ·  ADF              │
└─────────────────────────────────────────────────────────────────┘
```

---

## Fases del proyecto

| Fase | Carpeta | Descripción |
|------|---------|-------------|
| **1 — Generación de datos** | [`data-generation/`](data-generation/README.md) | Datos sintéticos con anomalías inyectadas, cargados en PostgreSQL via Docker |
| **2 — IaC** | [`infra/`](infra/README.md) | Infraestructura Azure aprovisionada con Terraform (azurerm v4) |
| **3 — Pipeline Medallion** | [`pipeline/`](pipeline/README.md) | ETL Bronze → Silver → Gold con ADF Mapping Data Flows (Python SDK) |
| **4 — Orquestación** | [`orchestration/`](orchestration/README.md) | Evidencia de ejecución en la nube, screenshots y log de runs |

---

## Stack tecnológico

| Capa | Tecnología |
|------|-----------|
| Generación de datos | Python 3.11, Faker, Pandas, Docker |
| Base de datos | PostgreSQL 16 (local) · Azure PostgreSQL Flexible Server (nube) |
| IaC | Terraform ≥ 1.5, provider `azurerm ~> 4.0` |
| Almacenamiento | Azure Data Lake Storage Gen2 (ADLS) |
| Orquestación ETL | Azure Data Factory — Mapping Data Flows |
| SDK pipeline | `azure-mgmt-datafactory` v6.0.0 (Python) |
| Secretos | Azure Key Vault |
| Contenerización | Docker + Docker Compose |

---

## Estructura del repositorio

```
technical_assignment_dataknow/
├── data-generation/        # Fase 1 — generación y carga de datos sintéticos
│   ├── generate_data.py
│   ├── load_data.py
│   ├── init_db.sql
│   ├── config.yaml
│   ├── entrypoint.sh
│   ├── Dockerfile
│   └── output/             # CSV + Parquet generados localmente
│
├── infra/                  # Fase 2 — IaC con Terraform
│   ├── main.tf
│   ├── variables.tf
│   ├── environments/
│   │   ├── dev.tfvars
│   │   └── backend-dev.hcl
│   ├── bootstrap/          # Storage Account para estado remoto
│   └── modules/
│       ├── resource_group/
│       ├── postgresql/
│       ├── storage/
│       ├── keyvault/
│       └── datafactory/
│
├── pipeline/               # Fase 3 — ETL Medallion (ADF Python SDK)
│   ├── run.py
│   ├── config.py
│   ├── datasets.py
│   ├── bronze.py
│   ├── silver.py
│   ├── gold.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── orchestration/          # Fase 4 — evidencia de ejecución en nube
│   ├── README.md
│   └── adf_pipeline_runs_logitrack.csv
│
├── docs/
│   └── screenshots/        # Capturas del portal Azure
│
└── docker-compose.yml      # PostgreSQL + data-generation + pipeline
```

---

## Inicio rápido

### Requisitos previos

- Docker Desktop
- Azure CLI (`az login` con cuenta activa)
- Terraform ≥ 1.5
- Suscripción Azure con cuota para PostgreSQL Flexible Server en `centralus`

### 1. Variables de entorno

```bash
cp .env.example .env
# Editar .env con POSTGRES_PASSWORD, PGADMIN_EMAIL, PGADMIN_PASSWORD
```

### 2. Generar y cargar datos

```bash
docker compose up data-generation
```

### 3. Aprovisionar infraestructura

```bash
cd infra/
terraform init -backend-config=environments/backend-dev.hcl
terraform apply -var-file=environments/dev.tfvars
```

### 4. Ejecutar pipelines Medallion

```powershell
$env:AZURE_ACCESS_TOKEN = az account get-access-token --query accessToken -o tsv

docker compose run --rm `
  -e AZURE_SUBSCRIPTION_ID=<subscription-id> `
  -e "AZURE_ACCESS_TOKEN=$env:AZURE_ACCESS_TOKEN" `
  pipeline --setup --trigger
```

---

## Anomalías en los datos

El conjunto de datos tiene tres anomalías intencionalmente inyectadas que el pipeline Silver detecta y marca:

| ID | Anomalía | Columna afectada | Volumen |
|----|----------|-----------------|---------|
| ANOMALY-1 | Filas duplicadas en `tms_envios` | `id_envio` | ~50 registros |
| ANOMALY-2 | Fecha de entrega real anterior a fecha de recepción | `fec_entrega_real < fec_recepcion` | ~1 % de envíos |
| ANOMALY-3 | Pesos inválidos (≤ 0 o > 500 kg) | `peso_kg` | ~1 % de envíos |

---

## Recursos Azure (entorno dev)

| Recurso | Nombre |
|---------|--------|
| Resource Group | `rg-logitrack-dev` |
| PostgreSQL | `pg-logitrack-dev` |
| Storage Account | `stlogitrackdev27` |
| Key Vault | `kv-lgt-dev-01` |
| Azure Data Factory | `adf-logitrack-dev` |
| Región | `centralus` |
