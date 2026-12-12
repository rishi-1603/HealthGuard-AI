# HealthGuard 360 - Azure ADLS Gen2 Storage Module
# Creates ADLS Gen2 storage account with hierarchical namespace enabled

resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}

resource "azurerm_storage_account" "adls" {
  name                     = var.storage_account_name
  resource_group_name      = azurerm_resource_group.this.name
  location                 = var.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  account_kind             = "StorageV2"

  # ADLS Gen2 - Enable hierarchical namespace
  is_hns_enabled = true

  # Network rules - allow access from VNet subnets
  network_rules {
    default_action             = "Deny"
    bypass                     = ["AzureServices"]
    virtual_network_subnet_ids = [
      var.subnet_storage_id,
      var.subnet_databricks_id,
    ]
  }

  # Enable blob versioning for data protection
  blob_properties {
    versioning_enabled = true
    change_feed_enabled = true
    delete_retention_policy {
      days = 30
    }
  }

  # Enable static website for any static assets
  static_website {
    index_document     = "index.html"
    error_404_document = "404.html"
  }

  tags = merge(var.tags, {
    "Purpose" = "ADLS Gen2 Data Lake"
  })
}

# Create containers for medallion architecture
resource "azurerm_storage_container" "bronze" {
  name                  = "bronze"
  storage_account_name  = azurerm_storage_account.adls.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "silver" {
  name                  = "silver"
  storage_account_name  = azurerm_storage_account.adls.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "gold" {
  name                  = "gold"
  storage_account_name  = azurerm_storage_account.adls.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "quarantine" {
  name                  = "quarantine"
  storage_account_name  = azurerm_storage_account.adls.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "checkpoints" {
  name                  = "checkpoints"
  storage_account_name  = azurerm_storage_account.adls.name
  container_access_type = "private"
}

# Create file systems for medallion architecture (ADLS Gen2)
resource "azurerm_storage_data_lake_gen2_filesystem" "bronze_fs" {
  name                 = "bronze"
  storage_account_id   = azurerm_storage_account.adls.id
  resource_group_name  = azurerm_resource_group.this.name
}

resource "azurerm_storage_data_lake_gen2_filesystem" "silver_fs" {
  name                 = "silver"
  storage_account_id   = azurerm_storage_account.adls.id
  resource_group_name  = azurerm_resource_group.this.name
}

resource "azurerm_storage_data_lake_gen2_filesystem" "gold_fs" {
  name                 = "gold"
  storage_account_id   = azurerm_storage_account.adls.id
  resource_group_name  = azurerm_resource_group.this.name
}

resource "azurerm_storage_data_lake_gen2_filesystem" "quarantine_fs" {
  name                 = "quarantine"
  storage_account_id   = azurerm_storage_account.adls.id
  resource_group_name  = azurerm_resource_group.this.name
}

# RBAC role assignments for service principals
resource "azurerm_role_assignment" "databricks_storage_blob_data_contributor" {
  scope                = azurerm_storage_account.adls.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = var.databricks_sp_object_id
  skip_service_principal_aad_check = true
}

resource "azurerm_role_assignment" "airflow_storage_blob_data_contributor" {
  scope                = azurerm_storage_account.adls.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = var.airflow_sp_object_id
  skip_service_principal_aad_check = true
}

# Diagnostic settings for monitoring
resource "azurerm_monitor_diagnostic_setting" "adls" {
  name                       = "adls-diagnostics"
  target_resource_id         = azurerm_storage_account.adls.id
  log_analytics_workspace_id = var.log_analytics_workspace_id

  log {
    category = "StorageRead"
    enabled  = true
  }
  log {
    category = "StorageWrite"
    enabled  = true
  }
  log {
    category = "StorageDelete"
    enabled  = true
  }

  metric {
    category = "Transactions"
    enabled  = true
  }
  metric {
    category = "Availability"
    enabled  = true
  }
}

# Outputs
output "storage_account_name" {
  value = azurerm_storage_account.adls.name
}

output "storage_account_id" {
  value = azurerm_storage_account.adls.id
}

output "primary_blob_endpoint" {
  value = azurerm_storage_account.adls.primary_blob_endpoint
}

output "primary_dfs_endpoint" {
  value = azurerm_storage_account.adls.primary_dfs_endpoint
}

output "container_names" {
  value = {
    bronze      = azurerm_storage_container.bronze.name
    silver      = azurerm_storage_container.silver.name
    gold        = azurerm_storage_container.gold.name
    quarantine  = azurerm_storage_container.quarantine.name
    checkpoints = azurerm_storage_container.checkpoints.name
  }
}

output "filesystem_names" {
  value = {
    bronze      = azurerm_storage_data_lake_gen2_filesystem.bronze_fs.name
    silver      = azurerm_storage_data_lake_gen2_filesystem.silver_fs.name
    gold        = azurerm_storage_data_lake_gen2_filesystem.gold_fs.name
    quarantine  = azurerm_storage_data_lake_gen2_filesystem.quarantine_fs.name
  }
}