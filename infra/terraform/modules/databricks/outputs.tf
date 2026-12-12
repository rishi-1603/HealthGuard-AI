# HealthGuard 360 - Databricks Module Outputs

output "workspace_url" {
  description = "Databricks workspace URL"
  value       = azurerm_databricks_workspace.this.workspace_url
}

output "workspace_id" {
  description = "Databricks workspace ID"
  value       = azurerm_databricks_workspace.this.id
}

output "managed_resource_group_name" {
  description = "Managed resource group name"
  value       = azurerm_databricks_workspace.this.managed_resource_group_name
}

output "workspace_url_hostname" {
  description = "Workspace URL hostname only"
  value       = replace(azurerm_databricks_workspace.this.workspace_url, "https://", "")
}