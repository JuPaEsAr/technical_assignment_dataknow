# =============================================================================
# PostgreSQL Module - Main Resources
# =============================================================================

# Generate admin password (used only if var.pg_admin_password is not provided)
resource "random_password" "pg_admin" {
  length  = 32
  special = true
}

locals {
  # Single source of truth for the admin password: this is what gets set on the
  # server AND what other modules (e.g. Key Vault) must reference — never
  # regenerate a separate random password downstream, or the two will diverge.
  resolved_admin_password = var.pg_admin_password != null && var.pg_admin_password != "" ? var.pg_admin_password : random_password.pg_admin.result
}

# PostgreSQL Flexible Server — public endpoint, no private networking, no HA
resource "azurerm_postgresql_flexible_server" "main" {
  name                = var.pg_name
  location            = var.location
  resource_group_name = var.resource_group_name
  version             = var.pg_version
  sku_name            = var.pg_sku
  administrator_login = var.pg_admin_user
  tags                = var.tags

  # Authentication (use provided password or generated)
  administrator_password = local.resolved_admin_password

  # Storage (in MB) - must be one of: 32768, 65536, 131072, 262144, 524288, 1048576, 2097152, 4193280, 4194304, 8388608, 16777216, 33553408
  storage_mb   = 32768 # 32 GB
  storage_tier = "P4"

  # Backup configuration
  backup_retention_days        = var.pg_backup_retention_days
  geo_redundant_backup_enabled = false

  public_network_access_enabled = true

  # Maintenance window
  maintenance_window {
    day_of_week  = 0
    start_hour   = 2
    start_minute = 0
  }

  # Azure auto-assigns an availability zone when zone is omitted. On subsequent
  # plans Terraform detects drift (config=null vs API=assigned zone) and tries to
  # change it, which Azure rejects unless swapping with the HA standby zone.
  lifecycle {
    ignore_changes = [zone]
  }
}

# Firewall rule: allow access from any public IP (generic/dev use — restrict in real environments)
resource "azurerm_postgresql_flexible_server_firewall_rule" "allow_all" {
  name             = "allow-all"
  server_id        = azurerm_postgresql_flexible_server.main.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "255.255.255.255"
}

# Database
resource "azurerm_postgresql_flexible_server_database" "main" {
  name      = "logitrack"
  server_id = azurerm_postgresql_flexible_server.main.id
  charset   = "utf8"
  collation = "en_US.utf8"
}
