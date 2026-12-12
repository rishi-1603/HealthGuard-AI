# HealthGuard 360 - Network Module Outputs

output "vnet_id" {
  description = "Virtual Network resource ID"
  value       = azurerm_virtual_network.this.id
}

output "vnet_address_space" {
  description = "VNet address space"
  value       = azurerm_virtual_network.this.address_space
}

output "subnet_ids" {
  description = "Map of subnet names to resource IDs"
  value = {
    private       = azurerm_subnet.private.id
    databricks    = azurerm_subnet.databricks.id
    storage       = azurerm_subnet.storage.id
    integration   = azurerm_subnet.integration.id
  }
}

output "nsg_ids" {
  description = "Map of NSG names to resource IDs"
  value = {
    private    = azurerm_network_security_group.private.id
    databricks = azurerm_network_security_group.databricks.id
    storage    = azurerm_network_security_group.storage.id
  }
}

output "private_dns_zone_ids" {
  description = "Private DNS zone IDs for private endpoints"
  value = {
    blob = azurerm_private_dns_zone.blob.id
    dfs  = azurerm_private_dns_zone.dfs.id
    sql  = azurerm_private_dns_zone.sql.id
  }
}