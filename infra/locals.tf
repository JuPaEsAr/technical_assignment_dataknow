# =============================================================================
# Local Values and Naming Conventions
# =============================================================================

locals {
  # Name prefix combining project and environment
  name_prefix = "${var.project_name}-${var.environment}"

  # Common tags - merge user tags with required tags
  common_tags = merge(var.tags, {
    environment = var.environment
    project     = var.project_name
    managed_by  = "terraform"
  })
}
