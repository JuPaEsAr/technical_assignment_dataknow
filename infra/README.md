# Fase 2 — Infraestructura como Código (IaC)

Aprovisionamiento completo de la infraestructura Azure para LogiTrack mediante **Terraform** (provider `azurerm ~> 4.0`). Todos los recursos exponen endpoint público (sin Private Endpoints), pensado para un entorno de desarrollo ágil y bajo costo. Soporta dos entornos (`dev` / `prod`) mediante archivos de variables y backend remoto separados.

---

## Evidencia del despliegue

### Resource Group

![Resource Group](../docs/screenshots/ResourceGroup.png)

### Key Vault

![Key Vault](../docs/screenshots/KeyVault.png)

### PostgreSQL Flexible Server

![PostgreSQL](../docs/screenshots/PostgreSQL.png)

### Storage Account (ADLS Gen2)

![Storage Account](../docs/screenshots/StorageAccount.png)

---

## Arquitectura

```
┌─────────────────────────────────────────────────────────────┐
│                       Azure (eastus2)                        │
│                                                                │
│  Resource Group                                               │
│                                                                │
│  Data Factory ─ orquestador Bronze → Silver → Gold             │
│    ├─ Linked Service → Storage (ADLS Gen2, storage key)        │
│    ├─ Linked Service → PostgreSQL (connection string)          │
│    └─ Linked Service → Key Vault (access policy, lee secrets)  │
│  Key Vault ── endpoint público (access policies) — fuente única │
│                de secretos                                     │
│  PostgreSQL ─ endpoint público (firewall abierto por defecto)  │
│  Storage ──── ADLS Gen2, containers bronze/silver/gold          │
└─────────────────────────────────────────────────────────────┘

Estado remoto (por entorno):
  Storage Account (bootstrap/) ── container "tfstate" ── auth por access key
```

> **Nota sobre RBAC**: este tenant (Azure for Students / UTB) bloquea por completo la creación (y lectura) de `Microsoft.Authorization/roleAssignments`, a cualquier scope. Por eso Key Vault usa **access policies** en vez de RBAC (tanto para Terraform como para Data Factory), y el backend de state usa **access key** en vez de `use_azuread_auth`. Ver la sección "Restricción de RBAC del tenant" más abajo.

## Componentes

| Componente | Descripción | Acceso |
|------------|-------------|--------|
| **resource_group** | Resource Group — único recurso, sin VNet (nada en el stack es VNet-bound) | — |
| **Data Factory** | Orquestador del pipeline medallion (Bronze/Silver/Gold) | Azure Data Factory Studio |
| **Key Vault** | Secrets (access policies) — fuente única de credenciales | Endpoint público |
| **PostgreSQL** | Flexible Server 16 | Endpoint público, firewall abierto |
| **Storage** | ADLS Gen2 (hierarchical namespace) — containers `bronze`/`silver`/`gold` | Endpoint público |

## Gestión de secretos

- Ninguna credencial está escrita en el código ni en los `.tfvars` versionados. `postgresql_admin_password` se deja en `null` para que Terraform la genere con el provider `random`, o se inyecta en runtime vía `TF_VAR_postgresql_admin_password` / secret de CI.
- El módulo `postgresql` es la **única** fuente de verdad para el password (`module.postgresql.admin_password`, `sensitive = true`); el módulo `keyvault` nunca genera uno propio, solo recibe y guarda el valor resuelto — así el secreto en Key Vault siempre coincide con el password real del servidor.
- El backend remoto usa access key (ver nota de RBAC abajo): la key nunca se commitea, se exporta como `ARM_ACCESS_KEY` justo antes de `terraform init` (comando exacto en `environments/backend-*.hcl`).
- Los Linked Services de Data Factory (Storage, PostgreSQL) usan storage account key / connection string directamente; el Linked Service de Key Vault permite además que datasets/pipelines referencien secretos por nombre en vez de embeber credenciales en el JSON del pipeline.

## Restricción de RBAC del tenant

Durante el despliegue se confirmó que este tenant (Azure for Students, UTB) bloquea **cualquier** operación de `Microsoft.Authorization/roleAssignments` — incluso un `az role assignment list` de solo lectura falla con `MissingSubscription`, a nivel de suscripción y de resource group. Esto no es un error de sintaxis ni de scope: es una restricción del tenant.

Esto cambió decisiones de diseño respecto al plan original (RBAC-first):

| Necesidad | Diseño original (bloqueado) | Diseño actual |
|-----------|------------------------------|----------------|
| Terraform escribe secrets en Key Vault | Role assignment "Key Vault Secrets Officer" | `azurerm_key_vault_access_policy` (no pasa por `Microsoft.Authorization`) |
| Data Factory lee secrets de Key Vault | Role assignment "Key Vault Secrets User" | `azurerm_key_vault_access_policy` para la managed identity de Data Factory |
| Backend de Terraform state | `use_azuread_auth = true` (RBAC) | Access key vía `ARM_ACCESS_KEY` (nunca commiteada) |

Si en algún momento se despliega en un tenant **sin** esa restricción (una suscripción normal, no de estudiante), lo correcto es revertir a RBAC: `rbac_authorization_enabled = true` en Key Vault + roles "Key Vault Secrets Officer"/"Key Vault Secrets User" (incluyendo a la managed identity de Data Factory), y `use_azuread_auth = true` en el backend.

## Backend remoto (estado de Terraform)

El estado **no** se guarda local ni se commitea (`*.tfstate` está en `.gitignore`). Se usa un backend `azurerm` (Storage Account), con un contenedor y blob distintos por entorno.

### 1. Bootstrap (una sola vez por entorno)

`bootstrap/` es un mini-proyecto Terraform aparte, con estado local (excepción justificada: no puede haber backend remoto antes de que el backend exista). Crea el Resource Group + Storage Account + Container donde vivirá el estado real.

```bash
cd bootstrap
terraform init
terraform apply -var="storage_account_name=stlogitracktfstatedev27"
# repetir para prod:
terraform apply -var="storage_account_name=stlogitracktfstateprod"
```

Los nombres de salida deben coincidir con los usados en `environments/backend-*.hcl`.

### 2. Exportar la access key del backend

```bash
export ARM_ACCESS_KEY=$(az storage account keys list \
  --resource-group rg-logitrack-tfstate \
  --account-name stlogitracktfstatedev27 \
  --query "[0].value" -o tsv)
```

(usar `stlogitracktfstateprod` para prod). La key nunca se escribe en ningún archivo — solo vive en la variable de entorno de tu shell.

### 3. Init del módulo raíz apuntando al backend

```bash
cd ..
terraform init -backend-config=environments/backend-dev.hcl
# o
terraform init -backend-config=environments/backend-prod.hcl
```

Cambiar de entorno implica re-ejecutar `terraform init -backend-config=... -reconfigure` (cada entorno tiene su propio blob de estado, nunca comparten state).

## Entornos (dev / prod)

Los tamaños de instancia, SKUs y nombres están parametrizados y separados por archivo (`environments/dev.tfvars`, `environments/prod.tfvars`) — no por workspaces, para evitar ambigüedad de backend por entorno.

| Variable | dev | prod |
|----------|-----|------|
| `postgresql_sku` | B_Standard_B1ms | GP_Standard_D2s_v3 |
| `storage_replication_type` | LRS | GRS |

Data Factory no tiene tamaño de instancia que parametrizar (PaaS serverless, se cobra por ejecución de pipeline/actividad) — mismo `adf_name` diferente por entorno, nada más.

## Quick Start

### 1. Prerrequisitos

```bash
az --version         # >= 2.50
terraform --version  # >= 1.5.0
```

### 2. Despliegue

```bash
az login

# una vez: crear el backend remoto (ver sección Backend remoto)
cd bootstrap && terraform init && terraform apply -var="storage_account_name=stlogitracktfstatedev27" && cd ..

export ARM_ACCESS_KEY=$(az storage account keys list \
  --resource-group rg-logitrack-tfstate \
  --account-name stlogitracktfstatedev27 \
  --query "[0].value" -o tsv)

terraform init -backend-config=environments/backend-dev.hcl
terraform validate
terraform plan -var-file=environments/dev.tfvars -out=tfplan
terraform apply tfplan
```

Para `prod`, sustituir `dev` por `prod` en los tres comandos (`backend-prod.hcl`, `prod.tfvars`).

Nombres como `keyvault_name`, `postgresql_name`, `storage_account_name` y `adf_name` deben ser **globalmente únicos** en Azure — editá `environments/<env>.tfvars` si el nombre por defecto ya existe.

### 3. Acceso

```bash
# Data Factory Studio (portal web para ver/editar pipelines)
# https://adf.azure.com/en/home?factory=<data_factory_id>
terraform output data_factory_name

# Todos los recursos creados están expuestos como outputs (ver `terraform output`)
terraform output postgresql_fqdn
terraform output key_vault_uri
terraform output storage_dfs_endpoint
```

## Estructura de Directorios

```
.
├── main.tf                    # Orquestación de módulos + backend remoto
├── variables.tf                # Variables de entrada (nombres, tamaños, región, entorno)
├── locals.tf                    # Valores locales
├── outputs.tf                    # Outputs — IDs/URLs/nombres de todos los recursos
├── bootstrap/                     # Crea el Storage Account del backend remoto (estado local, una vez)
├── environments/
│   ├── dev.tfvars                  # Variables del entorno dev
│   ├── prod.tfvars                  # Variables del entorno prod
│   ├── backend-dev.hcl               # Config del backend remoto — dev
│   └── backend-prod.hcl               # Config del backend remoto — prod
└── modules/
    ├── resource_group/                # Resource Group (único recurso)
    ├── datafactory/                     # Data Factory + Linked Services (Storage, PostgreSQL, Key Vault)
    ├── keyvault/                         # Key Vault (público, access policies) — fuente de secretos
    ├── postgresql/                        # PostgreSQL Flexible (público)
    └── storage/                            # Storage Account ADLS Gen2 (bronze/silver/gold)
```

## Outputs

Todos los recursos creados exponen su ID/nombre/URL como output raíz para ser consumidos por scripts externos (`terraform output -json <name>`):

| Output | Recurso |
|--------|---------|
| `resource_group_name` / `resource_group_id` | Resource Group |
| `key_vault_name`, `key_vault_id`, `key_vault_uri` | Key Vault |
| `postgresql_name`, `postgresql_id`, `postgresql_fqdn` | PostgreSQL |
| `storage_account_name`, `storage_account_id`, `storage_blob_endpoint`, `storage_dfs_endpoint` | Storage (ADLS Gen2) |
| `storage_bronze_container`, `storage_silver_container`, `storage_gold_container` | Storage — capas medallion |
| `data_factory_name`, `data_factory_id` | Data Factory |
| `deployment_summary` | Resumen de todos los recursos |

## Seguridad

Este entorno prioriza simplicidad sobre aislamiento de red:

- **Sin Private Endpoints**: Key Vault, PostgreSQL y Storage tienen endpoint público habilitado.
- **PostgreSQL**: regla de firewall abierta a todas las IPs (`0.0.0.0-255.255.255.255`) — restringila antes de usar datos reales.
- **State remoto**: nunca se commitea (`*.tfstate*` en `.gitignore`); auth al backend vía access key, inyectada por `ARM_ACCESS_KEY` (nunca escrita en archivo versionado) — ver "Restricción de RBAC del tenant".
- **`environments/*.tfvars`**: sí se versionan — no contienen secretos reales (password en `null`).

Para un entorno productivo real, agregá Private Endpoints y firewall rules restrictivas.

## Troubleshooting

### Error: "Resource name already exists"

Los nombres de Key Vault, PostgreSQL, Storage y Data Factory deben ser **globalmente únicos**. Editá `environments/<env>.tfvars` y agregá un sufijo.

### Destroy (eliminar todo)

```bash
# 1. Destruir los recursos de la app (Data Factory, Key Vault, PostgreSQL, Storage, resource group)
terraform destroy -var-file=environments/dev.tfvars

# 2. Destruir el backend de state (Resource Group + Storage Account de bootstrap)
cd bootstrap
terraform destroy -var="storage_account_name=stlogitracktfstatedev27"
cd ..
```

### Empezar 100% limpio (borrar todo el state local y de Azure)

Para resetear completamente (recursos en Azure + state local) y volver a un `terraform init` desde cero:

```bash
# Con recursos ya desplegados: destruir primero (ver "Destroy" arriba).
# Si el bootstrap ya no tiene state pero los recursos existen en Azure,
# hay que borrarlos manualmente: az group delete --name rg-logitrack-tfstate --yes

# Borrar todo rastro local de Terraform (state, locks, .terraform/, planes)
rm -rf .terraform .terraform.lock.hcl tfplan*
rm -rf bootstrap/.terraform bootstrap/.terraform.lock.hcl \
       bootstrap/terraform.tfstate bootstrap/terraform.tfstate.backup bootstrap/tfplan*

# Arrancar de cero (ver Quick Start)
cd bootstrap && terraform init
```

## Costos Estimados (mes, dev)

| Recurso | SKU | Costo aprox. |
|---------|-----|--------------|
| Data Factory | Pay-per-use (pipeline/actividad) | ~$1-10 (uso ligero de PoC) |
| PostgreSQL | B1ms (burstable) | ~$15-20 |
| Key Vault | Standard | ~$0.03/10k ops |
| Storage (ADLS Gen2) | Standard LRS | ~$0.02/GB + ops |
| Resource Group | — | ~$0 |
| **Total estimado** | | **~$20-35/mes** |

## Mantenimiento

```bash
terraform init -backend-config=environments/backend-dev.hcl -upgrade
terraform state list
terraform show
```

## Recursos

- [Terraform Azure Provider](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)
- [Azure Data Factory](https://learn.microsoft.com/en-us/azure/data-factory/)
- [azurerm backend](https://developer.hashicorp.com/terraform/language/backend/azurerm)
