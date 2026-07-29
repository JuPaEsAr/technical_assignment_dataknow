# =============================================================================
# Storage Module - Outputs
# =============================================================================

output "storage_account_name" {
  description = "Storage account name"
  value       = azurerm_storage_account.main.name
}

output "storage_account_id" {
  description = "Storage account resource ID"
  value       = azurerm_storage_account.main.id
}

output "primary_access_key" {
  description = "Primary storage access key"
  value       = azurerm_storage_account.main.primary_access_key
  sensitive   = true
}

output "primary_blob_endpoint" {
  description = "Primary blob service endpoint"
  value       = azurerm_storage_account.main.primary_blob_endpoint
}

output "connection_string" {
  description = "Primary connection string"
  value       = azurerm_storage_account.main.primary_connection_string
  sensitive   = true
}

# Medallion architecture containers (ADLS Gen2 filesystems)
output "bronze_container_name" {
  description = "Bronze layer container (filesystem) name"
  value       = azurerm_storage_data_lake_gen2_filesystem.bronze.name
}

output "silver_container_name" {
  description = "Silver layer container (filesystem) name"
  value       = azurerm_storage_data_lake_gen2_filesystem.silver.name
}

output "gold_container_name" {
  description = "Gold layer container (filesystem) name"
  value       = azurerm_storage_data_lake_gen2_filesystem.gold.name
}

output "primary_dfs_endpoint" {
  description = "Primary Data Lake Storage (DFS) endpoint"
  value       = azurerm_storage_account.main.primary_dfs_endpoint
}
