# HealthGuard 360 - Network Module Variables

variable "resource_group_name" {
  description = "Name of the resource group"
  type        = string
}

variable "location" {
  description = "Azure region"
  type        = string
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

variable "databricks_control_plane_ips" {
  description = "Databricks control plane IP ranges for NSG rules"
  type        = list(string)
  default = [
    "52.168.135.0/24",
    "52.168.136.0/24",
    "20.44.192.0/24",
    "20.44.193.0/24"
  ]
}

variable "storage_account_id" {
  description = "Storage account resource ID for private endpoint"
  type        = string
}

variable "tags" {
  description = "Common tags for all resources"
  type        = map(string)
}