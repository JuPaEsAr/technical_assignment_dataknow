variable "project_name" {
  description = "Project name used in resource naming"
  type        = string
  default     = "logitrack"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "eastus2"
}

variable "storage_account_name" {
  description = "Globally unique name for the tfstate Storage Account (3-24 chars, lowercase alphanumeric only). Use a different name per environment, e.g. stlogitracktfstatedev27 / stlogitracktfstateprod."
  type        = string
}

variable "tags" {
  description = "Tags applied to bootstrap resources"
  type        = map(string)
  default = {
    Project   = "logitrack"
    Owner     = "platform-team"
    ManagedBy = "terraform-bootstrap"
    Purpose   = "tfstate-backend"
  }
}
