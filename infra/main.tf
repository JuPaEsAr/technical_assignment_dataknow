# =============================================================================
# Providers and Backend Configuration
# =============================================================================

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 2.47"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
    time = {
      source  = "hashicorp/time"
      version = "~> 0.11"
    }
  }

  # Remote state — Azure Storage Account backend. Values are intentionally NOT
  # hardcoded here (no account names, no keys): supply them per environment via
  # -backend-config, e.g.:
  #   terraform init -backend-config=environments/backend-dev.hcl
  #   terraform init -backend-config=environments/backend-prod.hcl
  # Auth is via storage account access key, read from the ARM_ACCESS_KEY env
  # var at init time (never committed) — see environments/backend-*.hcl for
  # the exact `az storage account keys list` command. RBAC (`use_azuread_auth`)
  # was the original design but this tenant blocks
  # Microsoft.Authorization/roleAssignments entirely, so it isn't viable here.
  # See bootstrap/ for the one-time creation of the state Storage Account.
  backend "azurerm" {}
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy    = false
      recover_soft_deleted_key_vaults = true
    }
    resource_group {
      prevent_deletion_if_contains_resources = true
    }
  }
}

provider "azuread" {}

# =============================================================================
# Module Composition
# =============================================================================

module "resource_group" {
  source = "./modules/resource_group"

  location            = var.location
  resource_group_name = var.resource_group_name

  tags = var.tags
}

module "postgresql" {
  source = "./modules/postgresql"

  environment              = var.environment
  location                 = var.location
  project_name             = var.project_name
  resource_group_name      = module.resource_group.resource_group_name
  pg_name                  = var.postgresql_name
  pg_admin_password        = var.postgresql_admin_password
  pg_sku                   = var.postgresql_sku
  pg_backup_retention_days = var.postgresql_backup_retention_days

  tags = var.tags
}

module "storage" {
  source = "./modules/storage"

  environment              = var.environment
  location                 = var.location
  project_name             = var.project_name
  resource_group_name      = module.resource_group.resource_group_name
  storage_account_name     = var.storage_account_name
  account_tier             = var.storage_account_tier
  account_replication_type = var.storage_replication_type

  tags = var.tags
}

module "keyvault" {
  source = "./modules/keyvault"

  environment         = var.environment
  location            = var.location
  project_name        = var.project_name
  resource_group_name = module.resource_group.resource_group_name
  kv_name             = var.keyvault_name

  # Secrets — always sourced from the module that owns them, never regenerated here
  postgresql_admin_password    = module.postgresql.admin_password
  postgresql_connection_string = module.postgresql.connection_string

  # Storage secrets
  storage_connection_string = module.storage.connection_string
  storage_blob_endpoint     = module.storage.primary_blob_endpoint
  storage_account_key       = module.storage.primary_access_key

  tags = var.tags
}

module "datafactory" {
  source = "./modules/datafactory"

  environment         = var.environment
  location            = var.location
  project_name        = var.project_name
  resource_group_name = module.resource_group.resource_group_name
  adf_name            = var.adf_name

  kv_id                        = module.keyvault.kv_id
  storage_dfs_endpoint         = module.storage.primary_dfs_endpoint
  storage_account_key          = module.storage.primary_access_key
  postgresql_connection_string = module.postgresql.connection_string

  tags = var.tags
}
