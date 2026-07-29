# =============================================================================
# PostgreSQL Module - Variables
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

# PostgreSQL Configuration
variable "pg_name" {
  description = "PostgreSQL flexible server name (must be globally unique)"
  type        = string
  default     = "pg-example-prod"
}

variable "pg_version" {
  description = "PostgreSQL version"
  type        = string
  default     = "16"
}

variable "pg_sku" {
  description = "PostgreSQL SKU (B_Standard_B1ms = 1 vCPU, 2 GB RAM, burstable)"
  type        = string
  default     = "B_Standard_B1ms"
}

variable "pg_admin_user" {
  description = "PostgreSQL admin username"
  type        = string
  default     = "pgadmin"
}

variable "pg_admin_password" {
  description = "PostgreSQL admin password"
  type        = string
  sensitive   = true
  default     = null
}

variable "pg_backup_retention_days" {
  description = "PostgreSQL backup retention days (7-35 days)"
  type        = number
  default     = 7
}
