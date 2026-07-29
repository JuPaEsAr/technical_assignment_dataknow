# =============================================================================
# Environment: dev — generic/public, no HA, smallest cost-effective sizes
# Usage: terraform plan -var-file=environments/dev.tfvars
# =============================================================================

environment  = "dev"
location     = "centralus"
project_name = "logitrack"

# Resource Naming (must be globally unique for Key Vault, PostgreSQL, Storage)
resource_group_name  = "rg-logitrack-dev"
keyvault_name        = "kv-lgt-dev-01"
postgresql_name      = "pg-logitrack-dev"
storage_account_name = "stlogitrackdev27"
adf_name             = "adf-logitrack-dev"

# Secrets (leave null to auto-generate a random PostgreSQL password, stored in Key Vault)
postgresql_admin_username = "pgadmin"
postgresql_admin_password = null

# PostgreSQL — instance size
postgresql_sku                   = "B_Standard_B1ms"
postgresql_backup_retention_days = 7

# Storage — instance size / durability
storage_account_tier     = "Standard"
storage_replication_type = "LRS"

# Tags
tags = {
  Environment = "dev"
  Project     = "logitrack"
  Owner       = "platform-team"
  CostCenter  = "engineering"
  ManagedBy   = "terraform"
}
