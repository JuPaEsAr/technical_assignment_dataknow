output "resource_group_name" {
  description = "Resource group holding the tfstate Storage Account — use in backend-config resource_group_name"
  value       = azurerm_resource_group.tfstate.name
}

output "storage_account_name" {
  description = "Storage Account name — use in backend-config storage_account_name"
  value       = azurerm_storage_account.tfstate.name
}

output "container_name" {
  description = "Blob container name — use in backend-config container_name"
  value       = azurerm_storage_container.tfstate.name
}
