# =============================================================================
# Bootstrap — Remote State Backend
#
# Chicken-and-egg exception: Terraform can't create its own remote backend
# before it exists, so this tiny config keeps LOCAL state and is applied
# exactly once (per environment) to provision the Storage Account that the
# root module's `backend "azurerm" {}` then points to.
#
# After applying, the resulting bootstrap.tfstate must stay local and
# gitignored — it is not the application state, only the state for this
# one-time bootstrap resource.
# =============================================================================

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
}

resource "azurerm_resource_group" "tfstate" {
  name     = "rg-${var.project_name}-tfstate"
  location = var.location
  tags     = var.tags
}

resource "azurerm_storage_account" "tfstate" {
  name                = var.storage_account_name
  resource_group_name = azurerm_resource_group.tfstate.name
  location            = azurerm_resource_group.tfstate.location

  account_tier             = "Standard"
  account_replication_type = "LRS"
  min_tls_version          = "TLS1_2"

  # Access-key auth (not Azure AD/RBAC): this tenant blocks
  # Microsoft.Authorization/roleAssignments writes (and reads) entirely, so
  # `use_azuread_auth` for the backend is not viable here. The key itself is
  # never committed — pass it to `terraform init` via -backend-config or the
  # ARM_ACCESS_KEY env var, sourced from `az storage account keys list`.
  shared_access_key_enabled = true

  blob_properties {
    versioning_enabled = true
  }

  tags = var.tags
}

resource "azurerm_storage_container" "tfstate" {
  name                  = "tfstate"
  storage_account_id    = azurerm_storage_account.tfstate.id
  container_access_type = "private"
}
