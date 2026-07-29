# =============================================================================
# Environment: prod — generic/public, no HA (per project decision), larger sizes
# Usage: terraform plan -var-file=environments/prod.tfvars
# =============================================================================

environment  = "prod"
location     = "eastus2"
project_name = "logitrack"

# Resource Naming (must be globally unique for Key Vault, PostgreSQL, Storage)
resource_group_name  = "rg-logitrack-prod"
keyvault_name        = "kv-logitrack-prod"
postgresql_name      = "pg-logitrack-prod"
storage_account_name = "stlogitrackprod"
adf_name             = "adf-logitrack-prod"

# Secrets — set via TF_VAR_postgresql_admin_password or a CI secret, never here
postgresql_admin_username = "pgadmin"
postgresql_admin_password = null

# PostgreSQL — instance size
postgresql_sku                   = "GP_Standard_D2s_v3"
postgresql_backup_retention_days = 14

# Storage — instance size / durability
storage_account_tier     = "Standard"
storage_replication_type = "GRS"

# Tags
tags = {
  Environment = "prod"
  Project     = "logitrack"
  Owner       = "platform-team"
  CostCenter  = "engineering"
  ManagedBy   = "terraform"
}
