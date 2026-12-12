# HealthGuard 360 - Azure ADLS Gen2 Module Outputs

output "storage_account_name" {
  description = "Name of the ADLS Gen2 storage account"
  value       = azurerm_storage_account.adls.name
}

output "storage_account_id" {
  description = "Resource ID of the ADLS Gen2 storage account"
  value       = azurerm_storage_account.adls.id
}

output "primary_blob_endpoint" {
  description = "Primary blob service endpoint"
  value       = azurerm_storage_account.adls.primary_blob_endpoint
}

output "primary_dfs_endpoint" {
  description = "Primary DFS (Data Lake) endpoint"
  value       = azurerm_storage_account.adls.primary_dfs_endpoint
}

output "container_names" {
  description = "Names of the medallion containers"
  value = {
    bronze      = azurerm_storage_container.bronze.name
    silver      = azurerm_storage_container.silver.name
    gold        = azurerm_storage_container.gold.name
    quarantine  = azurerm_storage_container.quarantine.name
    checkpoints = azurerm_storage_container.checkpoints.name
  }
}

output "filesystem_names" {
  description = "Names of the ADLS Gen2 file systems"
  value = {
    bronze      = azurerm_storage_data_lake_gen2_filesystem.bronze_fs.name
    silver      = azurerm_storage_data_lake_gen2_filesystem.silver_fs.name
    gold        = azurerm_storage_data_lake_gen2_filesystem.gold_fs.name
    quarantine  = azurerm_storage_data_lake_gen2_filesystem.quarantine_fs.name
  }
}

output "storage_account_tier" {
  description = "Storage account tier (Standard/Premium)"
  value       = azurerm_storage_account.adls.account_tier
}