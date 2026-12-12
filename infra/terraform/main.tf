# HealthGuard 360 - Terraform Infrastructure
# Deploys Azure ADLS Gen2, Databricks, Network, and supporting infrastructure

terraform {
  required_version = ">= 1.8.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.100"
    }
    databricks = {
      source  = "databricks/databricks"
      version = "~> 1.25"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  backend "azurerm" {
    resource_group_name  = "healthguard-tfstate"
    storage_account_name = "healthguardtfstate"
    container_name       = "tfstate"
    key                  = "healthguard-360.tfstate"
  }
}

# ---------------------------------------------------------------------------
# Root module - orchestrates all sub-modules
# ---------------------------------------------------------------------------

module "network" {
  source = "./modules/network"

  resource_group_name = var.resource_group_name
  location            = var.location
  vnet_address_space  = var.vnet_address_space
  subnet_address_spaces = var.subnet_address_spaces
  tags                = var.tags

  databricks_control_plane_ips = var.databricks_control_plane_ips
  storage_account_id          = module.adls.storage_account_id
}

module "adls" {
  source = "./modules/azure-adls"

  resource_group_name      = var.resource_group_name
  location                 = var.location
  storage_account_name     = var.storage_account_name
  subnet_storage_id        = module.network.subnet_ids["storage"]
  subnet_databricks_id     = module.network.subnet_ids["databricks"]
  databricks_sp_object_id  = var.databricks_sp_object_id
  airflow_sp_object_id     = var.airflow_sp_object_id
  log_analytics_workspace_id = var.log_analytics_workspace_id
  tags                     = var.tags
}

module "databricks" {
  source = "./modules/databricks"

  resource_group_name       = var.resource_group_name
  location                  = var.location
  databricks_workspace_name = var.databricks_workspace_name
  databricks_tier           = var.databricks_tier
  environment               = var.environment
  vnet_address_space        = var.vnet_address_space
  subnet_databricks_id      = module.network.subnet_ids["databricks"]
  subnet_integration_id     = module.network.subnet_ids["integration"]
  customer_managed_key_id   = var.customer_managed_key_id
  storage_account_key       = var.storage_account_key
  postgres_password         = var.postgres_password
  kafka_sasl_password       = var.kafka_sasl_password
  github_username           = var.github_username
  github_token              = var.github_token
}

# ---------------------------------------------------------------------------
# Supporting resources
# ---------------------------------------------------------------------------

# Resource group
resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}

# Log Analytics workspace for monitoring
resource "azurerm_log_analytics_workspace" "this" {
  name                = "${var.resource_group_name}-logs"
  resource_group_name = azurerm_resource_group.this.name
  location            = var.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  tags                = var.tags
}

# Key Vault for secrets
resource "azurerm_key_vault" "this" {
  name                = "${var.resource_group_name}-kv"
  resource_group_name = azurerm_resource_group.this.name
  location            = var.location
  tenant_id           = data.azurerm_client_config.current.tenant_id
  sku_name            = "standard"
  purge_protection_enabled = true
  soft_delete_retention_days = 90

  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
    virtual_network_subnet_ids = [
      module.network.subnet_ids["private"],
      module.network.subnet_ids["databricks"],
    ]
  }

  tags = var.tags
}

# Key Vault secrets
resource "azurerm_key_vault_secret" "postgres_password" {
  name         = "postgres-password"
  value        = var.postgres_password
  key_vault_id = azurerm_key_vault.this.id
}

resource "azurerm_key_vault_secret" "storage_account_key" {
  name         = "storage-account-key"
  value        = var.storage_account_key
  key_vault_id = azurerm_key_vault.this.id
}

resource "azurerm_key_vault_secret" "databricks_token" {
  name         = "databricks-token"
  value        = var.databricks_token
  key_vault_id = azurerm_key_vault.this.id
}

resource "azurerm_key_vault_secret" "kafka_sasl_password" {
  name         = "kafka-sasl-password"
  value        = var.kafka_sasl_password
  key_vault_id = azurerm_key_vault.this.id
}

# Random suffix for unique names
resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

# Data sources
data "azurerm_client_config" "current" {}

# Outputs
output "resource_group_name" {
  value = azurerm_resource_group.this.name
}

output "location" {
  value = var.location
}

output "network" {
  value = module.network
}

output "adls" {
  value = module.adls
}

output "databricks" {
  value = module.databricks
}

output "log_analytics_workspace_id" {
  value = azurerm_log_analytics_workspace.this.id
}

output "key_vault_id" {
  value = azurerm_key_vault.this.id
}