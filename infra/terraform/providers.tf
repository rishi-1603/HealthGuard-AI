# HealthGuard 360 - Terraform Providers

provider "azurerm" {
  features {
    resource_group {
      prevent_deletion_if_contains_resources = false
    }
  }
  skip_provider_registration = true
}

provider "databricks" {
  host  = azurerm_databricks_workspace.this.workspace_url
  token = var.databricks_token
}

provider "random" {
  # For generating unique names
}