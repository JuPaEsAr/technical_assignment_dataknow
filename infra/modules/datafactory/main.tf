# =============================================================================
# Data Factory Module - Main Resources
# =============================================================================

# Azure Data Factory — orchestrator for the Bronze/Silver/Gold pipeline
resource "azurerm_data_factory" "main" {
  name                = var.adf_name
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags

  identity {
    type = "SystemAssigned"
  }
}

# Access Policy: ADF's managed identity can read secrets from Key Vault
# (connection strings, passwords). Access policy, not RBAC — this tenant
# blocks Microsoft.Authorization/roleAssignments entirely (see README).
resource "azurerm_key_vault_access_policy" "adf_secrets" {
  key_vault_id = var.kv_id
  tenant_id    = azurerm_data_factory.main.identity[0].tenant_id
  object_id    = azurerm_data_factory.main.identity[0].principal_id

  secret_permissions = ["Get", "List"]
}

# Linked Service: Key Vault — lets datasets/pipelines reference secrets by
# name instead of embedding connection strings in pipeline JSON.
resource "azurerm_data_factory_linked_service_key_vault" "main" {
  name            = "ls-keyvault"
  data_factory_id = azurerm_data_factory.main.id
  key_vault_id    = var.kv_id

  depends_on = [azurerm_key_vault_access_policy.adf_secrets]
}

# Linked Service: ADLS Gen2 (bronze/silver/gold data lake) — plain storage
# account key, same "basic auth, not RBAC" approach used everywhere else in
# this PoC.
resource "azurerm_data_factory_linked_service_data_lake_storage_gen2" "main" {
  name                = "ls-adls-${var.project_name}"
  data_factory_id     = azurerm_data_factory.main.id
  url                 = var.storage_dfs_endpoint
  storage_account_key = var.storage_account_key
}

# Linked Service: PostgreSQL Flexible Server — source system for Bronze ingestion.
# Uses azurerm_data_factory_linked_custom_service with type "AzurePostgreSql"
# because the legacy azurerm_data_factory_linked_service_postgresql maps to the
# deprecated ODBC-based connector which ADF rejects with "version not supported".
resource "azurerm_data_factory_linked_custom_service" "postgresql" {
  name            = "ls-postgresql-${var.project_name}"
  data_factory_id = azurerm_data_factory.main.id
  type            = "AzurePostgreSql"

  type_properties_json = jsonencode({
    connectionString = var.postgresql_connection_string
  })
}
