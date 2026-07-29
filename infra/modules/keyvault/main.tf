# =============================================================================
# Key Vault Module - Main Resources
# =============================================================================

data "azurerm_client_config" "current" {}

# Azure Key Vault — public endpoint, no private networking
#
# Access model: classic access policies, not RBAC. This tenant blocks
# Microsoft.Authorization/roleAssignments entirely (confirmed: even a
# read-only `az role assignment list` fails tenant-wide), so
# rbac_authorization_enabled = true would leave Terraform unable to grant
# itself (or AKS) permission to read/write secrets. Access policies are a
# Key Vault-native permission model (Microsoft.KeyVault/vaults/accessPolicies)
# and aren't affected by that restriction.
resource "azurerm_key_vault" "main" {
  name                       = var.kv_name
  location                   = var.location
  resource_group_name        = var.resource_group_name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = var.sku_name
  soft_delete_retention_days = 90
  purge_protection_enabled   = true # Prevent accidental permanent deletion of secrets
  rbac_authorization_enabled = false
  tags                       = var.tags

  public_network_access_enabled = true

  network_acls {
    default_action = "Allow"
    bypass         = "AzureServices"
  }
}

# Access Policy: Terraform's own identity manages secrets
resource "azurerm_key_vault_access_policy" "terraform" {
  key_vault_id = azurerm_key_vault.main.id
  tenant_id    = data.azurerm_client_config.current.tenant_id
  object_id    = data.azurerm_client_config.current.object_id

  secret_permissions = ["Get", "List", "Set", "Delete", "Purge"]
}

# Secrets in Key Vault
resource "azurerm_key_vault_secret" "postgresql_admin_password" {
  name         = "postgresql-admin-password"
  key_vault_id = azurerm_key_vault.main.id
  # Resolved by the postgresql module (module.postgresql.admin_password) — this
  # module never generates its own password, so the secret always matches the
  # real server credential.
  value = var.postgresql_admin_password

  depends_on = [azurerm_key_vault_access_policy.terraform]
}

# PostgreSQL connection string (after PostgreSQL is created, this will be updated)
resource "azurerm_key_vault_secret" "postgresql_connection_string" {
  name         = "postgresql-connection-string"
  key_vault_id = azurerm_key_vault.main.id
  value        = var.postgresql_connection_string != "" ? var.postgresql_connection_string : "Server not yet created"

  depends_on = [azurerm_key_vault_access_policy.terraform]
}

# Storage secrets
resource "azurerm_key_vault_secret" "storage_connection_string" {
  name         = "storage-connection-string"
  key_vault_id = azurerm_key_vault.main.id
  value        = var.storage_connection_string != "" ? var.storage_connection_string : "storage-not-created"

  depends_on = [azurerm_key_vault_access_policy.terraform]
}

resource "azurerm_key_vault_secret" "storage_blob_endpoint" {
  name         = "storage-blob-endpoint"
  key_vault_id = azurerm_key_vault.main.id
  value        = var.storage_blob_endpoint != "" ? var.storage_blob_endpoint : "storage-not-created"

  depends_on = [azurerm_key_vault_access_policy.terraform]
}

resource "azurerm_key_vault_secret" "storage_account_key" {
  name         = "storage-account-key"
  key_vault_id = azurerm_key_vault.main.id
  value        = var.storage_account_key != "" ? var.storage_account_key : "storage-not-created"

  depends_on = [azurerm_key_vault_access_policy.terraform]
}
