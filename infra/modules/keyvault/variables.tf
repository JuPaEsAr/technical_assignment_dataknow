# =============================================================================
# Key Vault Module - Variables
# =============================================================================

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "location" {
  description = "Azure region"
  type        = string
}

variable "project_name" {
  description = "Project name"
  type        = string
}

variable "resource_group_name" {
  description = "Resource group name"
  type        = string
}

variable "tags" {
  description = "Tags applied to resources"
  type        = map(string)
  default     = {}
}

# Key Vault Configuration
variable "kv_name" {
  description = "Key Vault name (must be globally unique)"
  type        = string
  default     = "kv-example-prod"
}

variable "sku_name" {
  description = "Key Vault SKU"
  type        = string
  default     = "standard"
}

# Connection strings (from other modules)
variable "postgresql_connection_string" {
  description = "PostgreSQL connection string"
  type        = string
  default     = ""
}

# Secrets (resolved output from the postgresql module — never generated here)
variable "postgresql_admin_password" {
  description = "Resolved PostgreSQL admin password (from module.postgresql.admin_password)"
  type        = string
  sensitive   = true
}

# Storage secrets (from Storage module)
variable "storage_connection_string" {
  description = "Storage account primary connection string"
  type        = string
  sensitive   = true
  default     = ""
}

variable "storage_blob_endpoint" {
  description = "Storage account primary blob endpoint"
  type        = string
  default     = ""
}

variable "storage_account_key" {
  description = "Storage account primary access key"
  type        = string
  sensitive   = true
  default     = ""
}
