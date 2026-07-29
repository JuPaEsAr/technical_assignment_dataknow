# =============================================================================
# Resource Group Module - Main Resources
# =============================================================================

# Resource Group — the only shared resource every other module needs.
# No VNet/subnet: nothing in this stack is VNet-bound (no AKS, no Private
# Endpoints, no delegated subnets) — see README for the history.
resource "azurerm_resource_group" "main" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}
