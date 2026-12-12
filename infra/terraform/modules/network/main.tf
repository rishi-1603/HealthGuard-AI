# HealthGuard 360 - Network Module
# Creates VNet, subnets, NSGs, and peering for secure network isolation

resource "azurerm_virtual_network" "this" {
  name                = "${var.resource_group_name}-vnet"
  resource_group_name = var.resource_group_name
  location            = var.location
  address_space       = [var.vnet_address_space]
  tags                = var.tags
}

resource "azurerm_subnet" "private" {
  name                 = "subnet-private"
  resource_group_name  = var.resource_group_name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = [var.subnet_address_spaces["subnet-private"]]
  service_endpoints    = ["Microsoft.Storage", "Microsoft.Sql"]
}

resource "azurerm_subnet" "databricks" {
  name                 = "subnet-databricks"
  resource_group_name  = var.resource_group_name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = [var.subnet_address_spaces["subnet-databricks"]]
  service_endpoints    = ["Microsoft.Storage", "Microsoft.Sql"]
  delegation {
    name = "databricks"
    service_delegation {
      name    = "Microsoft.Databricks/workspaces"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "storage" {
  name                 = "subnet-storage"
  resource_group_name  = var.resource_group_name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = [var.subnet_address_spaces["subnet-storage"]]
  service_endpoints    = ["Microsoft.Storage"]
}

resource "azurerm_subnet" "integration" {
  name                 = "subnet-integration"
  resource_group_name  = var.resource_group_name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = [var.subnet_address_spaces["subnet-integration"]]
  service_endpoints    = ["Microsoft.Storage", "Microsoft.Sql", "Microsoft.EventHub"]
}

# Network Security Groups
resource "azurerm_network_security_group" "private" {
  name                = "${var.resource_group_name}-nsg-private"
  resource_group_name = var.resource_group_name
  location            = var.location
  tags                = var.tags
}

resource "azurerm_subnet_network_security_group_association" "private" {
  subnet_id                 = azurerm_subnet.private.id
  network_security_group_id = azurerm_network_security_group.private.id
}

resource "azurerm_network_security_group" "databricks" {
  name                = "${var.resource_group_name}-nsg-databricks"
  resource_group_name = var.resource_group_name
  location            = var.location
  tags                = var.tags
}

resource "azurerm_subnet_network_security_group_association" "databricks" {
  subnet_id                 = azurerm_subnet.databricks.id
  network_security_group_id = azurerm_network_security_group.databricks.id
}

resource "azurerm_network_security_group" "storage" {
  name                = "${var.resource_group_name}-nsg-storage"
  resource_group_name = var.resource_group_name
  location            = var.location
  tags                = var.tags
}

resource "azurerm_subnet_network_security_group_association" "storage" {
  subnet_id                 = azurerm_subnet.storage.id
  network_security_group_id = azurerm_network_security_group.storage.id
}

# NSG Rules
resource "azurerm_network_security_rule" "allow_vnet_inbound" {
  name                        = "AllowVNetInbound"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "*"
  source_address_prefix       = "VirtualNetwork"
  destination_address_prefix  = "VirtualNetwork"
  source_port_range           = "*"
  destination_port_range      = "*"
  network_security_group_name = azurerm_network_security_group.private.name
  resource_group_name         = var.resource_group_name
}

resource "azurerm_network_security_rule" "allow_azure_load_balancer" {
  name                        = "AllowAzureLoadBalancerInbound"
  priority                    = 110
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "*"
  source_address_prefix       = "AzureLoadBalancer"
  destination_address_prefix  = "VirtualNetwork"
  source_port_range           = "*"
  destination_port_range      = "*"
  network_security_group_name = azurerm_network_security_group.private.name
  resource_group_name         = var.resource_group_name
}

resource "azurerm_network_security_rule" "deny_all_inbound" {
  name                        = "DenyAllInbound"
  priority                    = 4096
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_address_prefix       = "*"
  destination_address_prefix  = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  network_security_group_name = azurerm_network_security_group.private.name
  resource_group_name         = var.resource_group_name
}

# Databricks specific NSG rules
resource "azurerm_network_security_rule" "databricks_control_plane" {
  name                        = "AllowDatabricksControlPlane"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_address_prefixes     = var.databricks_control_plane_ips
  destination_address_prefix  = "VirtualNetwork"
  destination_port_ranges     = ["22", "443", "8443", "4430-4440"]
  network_security_group_name = azurerm_network_security_group.databricks.name
  resource_group_name         = var.resource_group_name
}

# Storage NSG rules
resource "azurerm_network_security_rule" "storage_allow_vnet" {
  name                        = "AllowVNetToStorage"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_address_prefix       = "VirtualNetwork"
  destination_address_prefix  = "*"
  destination_port_ranges     = ["443"]
  network_security_group_name = azurerm_network_security_group.storage.name
  resource_group_name         = var.resource_group_name
}

resource "azurerm_network_security_rule" "storage_deny_internet" {
  name                        = "DenyInternetToStorage"
  priority                    = 4096
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_address_prefix       = "Internet"
  destination_address_prefix  = "*"
  destination_port_ranges     = ["*"]
  network_security_group_name = azurerm_network_security_group.storage.name
  resource_group_name         = var.resource_group_name
}

# Private DNS zones
resource "azurerm_private_dns_zone" "blob" {
  name                = "privatelink.blob.core.windows.net"
  resource_group_name = var.resource_group_name
}

resource "azurerm_private_dns_zone" "dfs" {
  name                = "privatelink.dfs.core.windows.net"
  resource_group_name = var.resource_group_name
}

resource "azurerm_private_dns_zone" "sql" {
  name                = "privatelink.database.windows.net"
  resource_group_name = var.resource_group_name
}

resource "azurerm_private_dns_zone_virtual_network_link" "blob_link" {
  name                  = "vnet-link-blob"
  private_dns_zone_name = azurerm_private_dns_zone.blob.name
  virtual_network_id    = azurerm_virtual_network.this.id
  resource_group_name   = var.resource_group_name
  registration_enabled  = false
}

resource "azurerm_private_dns_zone_virtual_network_link" "dfs_link" {
  name                  = "vnet-link-dfs"
  private_dns_zone_name = azurerm_private_dns_zone.dfs.name
  virtual_network_id    = azurerm_virtual_network.this.id
  resource_group_name   = var.resource_group_name
  registration_enabled  = false
}

resource "azurerm_private_dns_zone_virtual_network_link" "sql_link" {
  name                  = "vnet-link-sql"
  private_dns_zone_name = azurerm_private_dns_zone.sql.name
  virtual_network_id    = azurerm_virtual_network.this.id
  resource_group_name   = var.resource_group_name
  registration_enabled  = false
}

# Private endpoints for storage
resource "azurerm_private_endpoint" "storage_blob" {
  name                = "${var.storage_account_name}-pe-blob"
  resource_group_name = var.resource_group_name
  location            = var.location
  subnet_id           = azurerm_subnet.storage.id
  private_service_connection {
    name                           = "${var.storage_account_name}-psc-blob"
    private_connection_resource_id = var.storage_account_id
    subresource_names              = ["blob"]
    is_manual_connection           = false
  }
  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.blob.id]
  }
}

resource "azurerm_private_endpoint" "storage_dfs" {
  name                = "${var.storage_account_name}-pe-dfs"
  resource_group_name = var.resource_group_name
  location            = var.location
  subnet_id           = azurerm_subnet.storage.id
  private_service_connection {
    name                           = "${var.storage_account_name}-psc-dfs"
    private_connection_resource_id = var.storage_account_id
    subresource_names              = ["dfs"]
    is_manual_connection           = false
  }
  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.dfs.id]
  }
}

# Outputs
output "vnet_id" {
  value = azurerm_virtual_network.this.id
}

output "vnet_address_space" {
  value = azurerm_virtual_network.this.address_space
}

output "subnet_ids" {
  value = {
    private       = azurerm_subnet.private.id
    databricks    = azurerm_subnet.databricks.id
    storage       = azurerm_subnet.storage.id
    integration   = azurerm_subnet.integration.id
  }
}

output "nsg_ids" {
  value = {
    private    = azurerm_network_security_group.private.id
    databricks = azurerm_network_security_group.databricks.id
    storage    = azurerm_network_security_group.storage.id
  }
}

output "private_dns_zone_ids" {
  value = {
    blob = azurerm_private_dns_zone.blob.id
    dfs  = azurerm_private_dns_zone.dfs.id
    sql  = azurerm_private_dns_zone.sql.id
  }
}