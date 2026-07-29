# =============================================================================
# PostgreSQL Module - Outputs
# =============================================================================

output "name" {
  description = "PostgreSQL server name"
  value       = azurerm_postgresql_flexible_server.main.name
}

output "id" {
  description = "PostgreSQL server ID"
  value       = azurerm_postgresql_flexible_server.main.id
}

output "fqdn" {
  description = "PostgreSQL fully qualified domain name"
  value       = azurerm_postgresql_flexible_server.main.fqdn
}

output "connection_string" {
  description = "PostgreSQL connection string (for Key Vault)"
  value       = "postgresql://${var.pg_admin_user}:${local.resolved_admin_password}@${azurerm_postgresql_flexible_server.main.fqdn}:5432/logitrack"
  sensitive   = true
}

output "administrator_login" {
  description = "PostgreSQL admin username"
  value       = var.pg_admin_user
}

output "admin_password" {
  description = "Resolved PostgreSQL admin password (provided via var.pg_admin_password, or generated if not set). Single source of truth — reference this from Key Vault instead of re-generating a password elsewhere."
  value       = local.resolved_admin_password
  sensitive   = true
}