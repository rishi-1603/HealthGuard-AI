# HealthGuard 360 - Terraform Variables

variable "location" {
  description = "Azure region for resource deployment"
  type        = string
  default     = "East US 2"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "resource_group_name" {
  description = "Name of the resource group"
  type        = string
  default     = "healthguard-rg"
}

variable "storage_account_name" {
  description = "Name for the ADLS Gen2 storage account (must be globally unique)"
  type        = string
  default     = "healthguardlake"
}

variable "databricks_workspace_name" {
  description = "Name for the Databricks workspace"
  type        = string
  default     = "healthguard-databricks"
}

variable "databricks_tier" {
  description = "Databricks pricing tier"
  type        = string
  default     = "premium"
}

variable "vnet_address_space" {
  description = "VNet address space CIDR"
  type        = string
  default     = "10.0.0.0/16"
}

variable "subnet_address_spaces" {
  description = "Map of subnet names to CIDR blocks"
  type        = map(string)
  default = {
    "subnet-private"     = "10.0.1.0/24"
    "subnet-databricks"  = "10.0.2.0/24"
    "subnet-storage"     = "10.0.3.0/24"
    "subnet-integration" = "10.0.4.0/24"
  }
}

variable "tags" {
  description = "Common tags for all resources"
  type        = map(string)
  default = {
    "Project"     = "HealthGuard-360"
    "Environment" = "production"
    "Owner"       = "data-engineering"
    "CostCenter"  = "analytics"
  }
}

variable "databricks_admin_user" {
  description = "Databricks admin user email"
  type        = string
  default     = "admin@healthguard.local"
}

variable "databricks_token" {
  description = "Databricks personal access token (for provider)"
  type        = string
  sensitive   = true
}