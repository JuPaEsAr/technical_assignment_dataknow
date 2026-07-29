# =============================================================================
# Key Vault Module - Outputs
# =============================================================================

output "kv_name" {
  description = "Key Vault name"
  value       = azurerm_key_vault.main.name
}

output "kv_id" {
  description = "Key Vault resource ID"
  value       = azurerm_key_vault.main.id
}

output "kv_uri" {
  description = "Key Vault URI"
  value       = azurerm_key_vault.main.vault_uri
}

output "kv_tenant_id" {
  description = "Key Vault tenant ID"
  value       = azurerm_key_vault.main.tenant_id
}
