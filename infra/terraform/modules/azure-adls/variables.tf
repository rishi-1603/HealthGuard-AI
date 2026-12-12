# HealthGuard 360 - Azure ADLS Gen2 Module Variables

variable "resource_group_name" {
  description = "Name of the resource group"
  type        = string
}

variable "location" {
  description = "Azure region for resource deployment"
  type        = string
}

variable "storage_account_name" {
  description = "Name for the ADLS Gen2 storage account (must be globally unique)"
  type        = string
}

variable "subnet_storage_id" {
  description = "Subnet ID for storage access"
  type        = string
}

variable "subnet_databricks_id" {
  description = "Subnet ID for Databricks access"
  type        = string
}

variable "databricks_sp_object_id" {
  description = "Databricks service principal object ID for RBAC"
  type        = string
}

variable "airflow_sp_object_id" {
  description = "Airflow service principal object ID for RBAC"
  type        = string
}

variable "log_analytics_workspace_id" {
  description = "Log Analytics workspace ID for diagnostic logs"
  type        = string
}

variable "tags" {
  description = "Common tags for all resources"
  type        = map(string)
}