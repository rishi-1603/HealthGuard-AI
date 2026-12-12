# HealthGuard 360 - Databricks Workspace Module
# Deploys Azure Databricks workspace with secure configuration

resource "azurerm_resource_group" "databricks" {
  name     = "${var.resource_group_name}-databricks"
  location = var.location
  tags     = var.tags
}

resource "azurerm_databricks_workspace" "this" {
  name                         = var.databricks_workspace_name
  resource_group_name          = azurerm_resource_group.databricks.name
  location                     = var.location
  sku                          = var.databricks_tier
  managed_resource_group_name  = "${azurerm_resource_group.databricks.name}-managed"
  
  # VNet injection for secure connectivity
  vnet_address_space = var.vnet_address_space
  subnet_ids = {
    public_subnet_id  = var.subnet_databricks_id
    private_subnet_id = var.subnet_integration_id
  }

  # Enable Unity Catalog
  enable_no_public_ip = true
  
  # Security configuration
  public_network_access_enabled = false
  
  # Encryption
  customer_managed_key {
    key_vault_key_id = var.customer_managed_key_id
  }

  tags = merge(var.tags, {
    "Purpose" = "Databricks Workspace"
  })
}

# Databricks provider configuration (requires workspace URL)
resource "databricks_mws_credentials" "this" {
  account_id = azurerm_client_config.current.tenant_id
}

# Workspace configuration
resource "databricks_token" "admin" {
  comment          = "HealthGuard 360 Admin Token"
  lifetime_seconds = 0  # No expiration
}

# Cluster policy for cost control
resource "databricks_cluster_policy" "healthguard_standard" {
  name = "HealthGuard Standard Policy"
  definition = jsonencode({
    "spark_version" = {
      "type": "fixed",
      "value": "14.3.x-scala2.12"
    },
    "node_type_id" = {
      "type": "fixed",
      "value": "Standard_DS3_v2"
    },
    "num_workers" = {
      "type": "range",
      "min_value": 1,
      "max_value": 10
    },
    "driver_node_type_id" = {
      "type": "fixed",
      "value": "Standard_DS3_v2"
    },
    "autotermination_minutes" = {
      "type": "fixed",
      "value": 30
    },
    "autoscale" = {
      "type": "fixed",
      "value": {
        "min_workers": 1,
        "max_workers": 10
      }
    },
    "spark_conf" = {
      "type": "fixed",
      "value": {
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.coalescePartitions.enabled": "true",
        "spark.sql.adaptive.skewJoin.enabled": "true"
      }
    },
    "custom_tags" = {
      "type": "fixed",
      "value": {
        "Project": "HealthGuard-360",
        "Environment": var.environment
      }
    }
  }
}

# Default cluster for jobs
resource "databricks_job_cluster" "healthguard_job" {
  job_cluster_key = "healthguard-standard"
  new_cluster = {
    spark_version = "14.3.x-scala2.12"
    node_type_id  = "Standard_DS3_v2"
    num_workers   = 2
    driver_node_type_id = "Standard_DS3_v2"
    autotermination_minutes = 30
    autoscale {
      min_workers = 1
      max_workers = 5
    }
    spark_conf = {
      "spark.sql.adaptive.enabled"         = "true"
      "spark.sql.adaptive.coalescePartitions.enabled" = "true"
      "spark.sql.adaptive.skewJoin.enabled" = "true"
    }
    custom_tags = {
      "Project"     = "HealthGuard-360",
      "Environment" = var.environment
    }
  }
}

# Instance pool for cost optimization
resource "databricks_instance_pool" "healthguard_pool" {
  instance_pool_name = "healthguard-pool"
  min_idle_instances = 1
  max_capacity       = 10
  node_type_id       = "Standard_DS3_v2"
  preloaded_spark_versions = ["14.3.x-scala2.12"]
  aws_attributes {
    availability = "SPOT_WITH_FALLBACK"
    spot_bid_price_percent = 50
  }
}

# Secret scopes for secure credentials
resource "databricks_secret_scope" "healthguard_secrets" {
  name = "healthguard-secrets"
  initial_manage_principal = "users"
}

resource "databricks_secret" "storage_account_key" {
  key          = "storage-account-key"
  string_value = var.storage_account_key
  scope        = databricks_secret_scope.healthguard_secrets.name
}

resource "databricks_secret" "postgres_password" {
  key          = "postgres-password"
  string_value = var.postgres_password
  scope        = databricks_secret_scope.healthguard_secrets.name
}

resource "databricks_secret" "kafka_sasl_password" {
  key          = "kafka-sasl-password"
  string_value = var.kafka_sasl_password
  scope        = databricks_secret_scope.healthguard_secrets.name
}

# SQL warehouse for SQL analytics
resource "databricks_sql_warehouse" "healthguard_warehouse" {
  name          = "HealthGuard SQL Warehouse"
  cluster_size  = "Small"
  min_num_clusters = 1
  max_num_clusters = 3
  auto_stop_mins = 30
  tags = {
    "Project"     = "HealthGuard-360"
    "Environment" = var.environment
  }
}

# Git credentials for notebook sync
resource "databricks_git_credential" "github" {
  git_provider = "gitHub"
  git_username = var.github_username
  personal_access_token = var.github_token
}

# Repo for notebooks
resource "databricks_repo" "healthguard_notebooks" {
  path       = "/Repos/healthguard/notebooks"
  url        = "https://github.com/rishi-1603/HealthGuard-AI.git"
  provider   = "gitHub"
  branch     = "main"
  git_credential_id = databricks_git_credential.github.id
}

# Outputs
output "workspace_url" {
  value = azurerm_databricks_workspace.this.workspace_url
}

output "workspace_id" {
  value = azurerm_databricks_workspace.this.id
}

output "managed_resource_group_name" {
  value = azurerm_databricks_workspace.this.managed_resource_group_name
}