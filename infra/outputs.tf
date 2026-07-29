# =============================================================================
# Outputs
# =============================================================================

output "resource_group_name" {
  description = "Name of the main resource group"
  value       = module.resource_group.resource_group_name
}

output "resource_group_id" {
  description = "Resource group ID"
  value       = module.resource_group.resource_group_id
}

output "location" {
  description = "Azure region used for deployment"
  value       = var.location
}

# =============================================================================
# Key Vault Outputs
# =============================================================================

output "key_vault_uri" {
  description = "Key Vault URI"
  value       = module.keyvault.kv_uri
}

output "key_vault_name" {
  description = "Key Vault name"
  value       = module.keyvault.kv_name
}

output "key_vault_id" {
  description = "Key Vault resource ID"
  value       = module.keyvault.kv_id
}

# =============================================================================
# PostgreSQL Outputs
# =============================================================================

output "postgresql_fqdn" {
  description = "PostgreSQL fully qualified domain name"
  value       = module.postgresql.fqdn
}

output "postgresql_name" {
  description = "PostgreSQL server name"
  value       = module.postgresql.name
}

output "postgresql_id" {
  description = "PostgreSQL server resource ID"
  value       = module.postgresql.id
}

# =============================================================================
# Storage Outputs
# =============================================================================

output "storage_account_name" {
  description = "Storage account name"
  value       = module.storage.storage_account_name
}

output "storage_account_id" {
  description = "Storage account resource ID"
  value       = module.storage.storage_account_id
}

output "storage_blob_endpoint" {
  description = "Storage account primary blob endpoint"
  value       = module.storage.primary_blob_endpoint
}

output "storage_dfs_endpoint" {
  description = "Storage account primary Data Lake (DFS) endpoint"
  value       = module.storage.primary_dfs_endpoint
}

output "storage_bronze_container" {
  description = "Bronze layer container (filesystem) name"
  value       = module.storage.bronze_container_name
}

output "storage_silver_container" {
  description = "Silver layer container (filesystem) name"
  value       = module.storage.silver_container_name
}

output "storage_gold_container" {
  description = "Gold layer container (filesystem) name"
  value       = module.storage.gold_container_name
}

# =============================================================================
# Data Factory Outputs
# =============================================================================

output "data_factory_name" {
  description = "Data Factory name"
  value       = module.datafactory.data_factory_name
}

output "data_factory_id" {
  description = "Data Factory resource ID"
  value       = module.datafactory.data_factory_id
}

# =============================================================================
# Summary
# =============================================================================

output "deployment_summary" {
  description = "Summary of deployed resources"
  value = {
    resource_group = module.resource_group.resource_group_name
    key_vault      = module.keyvault.kv_name
    postgresql     = module.postgresql.name
    storage        = module.storage.storage_account_name
    data_factory   = module.datafactory.data_factory_name
  }
}
