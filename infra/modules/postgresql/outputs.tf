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
  description = "PostgreSQL connection string in ADO.NET keyword-value format required by ADF linked service v1.0"
  value       = "Server=${azurerm_postgresql_flexible_server.main.fqdn};Port=5432;Database=logitrack;User Id=${var.pg_admin_user};Password=${local.resolved_admin_password};SSL Mode=Require;"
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