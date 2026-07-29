# =============================================================================
# Data Factory Module - Variables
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

# Data Factory Configuration
variable "adf_name" {
  description = "Data Factory name (must be globally unique)"
  type        = string
  default     = "adf-example-dev"
}

variable "kv_id" {
  description = "Key Vault resource ID for the Key Vault linked service and access policy"
  type        = string
}

variable "storage_dfs_endpoint" {
  description = "ADLS Gen2 primary DFS endpoint URL (for the Storage linked service)"
  type        = string
}

variable "storage_account_key" {
  description = "ADLS Gen2 storage account key (for the Storage linked service)"
  type        = string
  sensitive   = true
}

variable "postgresql_connection_string" {
  description = "PostgreSQL connection string (for the PostgreSQL linked service)"
  type        = string
  sensitive   = true
}
