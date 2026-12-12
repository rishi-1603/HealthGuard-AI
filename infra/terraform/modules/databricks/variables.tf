# HealthGuard 360 - Databricks Module Variables

variable "resource_group_name" {
  description = "Base resource group name"
  type        = string
}

variable "location" {
  description = "Azure region"
  type        = string
}

variable "databricks_workspace_name" {
  description = "Name for the Databricks workspace"
  type        = string
}

variable "databricks_tier" {
  description = "Databricks pricing tier (standard/premium)"
  type        = string
  default     = "premium"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "prod"
}

variable "vnet_address_space" {
  description = "VNet address space CIDR"
  type        = string
}

variable "subnet_databricks_id" {
  description = "Subnet ID for Databricks public subnet"
  type        = string
}

variable "subnet_integration_id" {
  description = "Subnet ID for Databricks private subnet"
  type        = string
}

variable "databricks_workspace_name" {
  description = "Name for the Databricks workspace"
  type        = string
}

variable "databricks_tier" {
  description = "Databricks pricing tier"
  type        = string
  default     = "premium"
}

variable "customer_managed_key_id" {
  description = "Key Vault key ID for customer-managed encryption"
  type        = string
}

variable "databricks_admin_user" {
  description = "Databricks admin user email"
  type        = string
}

variable "databricks_token" {
  description = "Databricks personal access token"
  type        = string
  sensitive   = true
}

variable "storage_account_key" {
  description = "Storage account key for secret scope"
  type        = string
  sensitive   = true
}

variable "postgres_password" {
  description = "PostgreSQL password for secret scope"
  type        = string
  sensitive   = true
}

variable "kafka_sasl_password" {
  description = "Kafka SASL password for secret scope"
  type        = string
  sensitive   = true
}

variable "github_username" {
  description = "GitHub username for repo sync"
  type        = string
}

variable "github_token" {
  description = "GitHub personal access token"
  type        = string
  sensitive   = true
}