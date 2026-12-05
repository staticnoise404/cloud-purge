data "azurerm_subscription" "current" {}

locals {
  # First run = tomorrow at schedule_time IST (Azure needs a start time in the future)
  start_time = "${formatdate("YYYY-MM-DD", timeadd(timestamp(), "24h"))}T${var.schedule_time}:00+05:30"
}

resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}

# ---------------------------------------------------------------------------
# Automation Account + managed identity
# ---------------------------------------------------------------------------

resource "azurerm_automation_account" "this" {
  name                = var.automation_account_name
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku_name            = "Basic"
  tags                = var.tags

  identity {
    type = "SystemAssigned"
  }
}

# Read, tag and delete resources across the subscription
resource "azurerm_role_assignment" "cleanup" {
  scope                = data.azurerm_subscription.current.id
  role_definition_name = "Contributor"
  principal_id         = azurerm_automation_account.this.identity[0].principal_id
}

# ---------------------------------------------------------------------------
# Audit log storage (identity-based access only, versioned, retained)
# ---------------------------------------------------------------------------

resource "azurerm_storage_account" "audit" {
  name                            = var.audit_storage_account_name
  resource_group_name             = azurerm_resource_group.this.name
  location                        = azurerm_resource_group.this.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  tags                            = var.tags

  # The runbook writes with its managed identity, not keys. To switch keys off entirely,
  # set shared_access_key_enabled = false and storage_use_azuread = true in the provider.

  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = 30
    }

    container_delete_retention_policy {
      days = 30
    }
  }
}

resource "azurerm_storage_container" "audit" {
  name                  = "cloudpurge-audit"
  storage_account_id    = azurerm_storage_account.audit.id
  container_access_type = "private"
}

resource "azurerm_role_assignment" "audit_writer" {
  scope                = azurerm_storage_account.audit.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_automation_account.this.identity[0].principal_id
}

resource "azurerm_storage_management_policy" "audit" {
  storage_account_id = azurerm_storage_account.audit.id

  rule {
    name    = "expire-audit-logs"
    enabled = true

    filters {
      blob_types   = ["blockBlob"]
      prefix_match = ["cloudpurge-audit/"]
    }

    actions {
      base_blob {
        tier_to_cool_after_days_since_modification_greater_than = 30
        delete_after_days_since_modification_greater_than       = var.audit_retention_days
      }
    }
  }
}

# ---------------------------------------------------------------------------
# Runbook + daily schedule
# ---------------------------------------------------------------------------

resource "azurerm_automation_runbook" "cloudpurge" {
  name                    = "Invoke-CloudPurge"
  location                = azurerm_resource_group.this.location
  resource_group_name     = azurerm_resource_group.this.name
  automation_account_name = azurerm_automation_account.this.name
  runbook_type            = "PowerShell72"
  log_progress            = true
  log_verbose             = false
  description             = "CloudPurge: discover unused resources, require approval, hold a grace period, re-check, delete and audit."
  content                 = file("${path.module}/../runbooks/Invoke-CloudPurge.ps1")
  tags                    = var.tags
}

resource "azurerm_automation_schedule" "daily" {
  name                    = "cloudpurge-daily"
  resource_group_name     = azurerm_resource_group.this.name
  automation_account_name = azurerm_automation_account.this.name
  frequency               = "Day"
  interval                = 1
  timezone                = "Asia/Kolkata"
  start_time              = local.start_time
  description             = "Runs CloudPurge once a day."

  lifecycle {
    ignore_changes = [start_time]
  }
}

# Parameter names must be lowercase here
resource "azurerm_automation_job_schedule" "daily" {
  resource_group_name     = azurerm_resource_group.this.name
  automation_account_name = azurerm_automation_account.this.name
  schedule_name           = azurerm_automation_schedule.daily.name
  runbook_name            = azurerm_automation_runbook.cloudpurge.name

  parameters = {
    mode                  = var.mode
    requireapproval       = tostring(var.require_approval)
    gracedays             = tostring(var.grace_days)
    snapshotretentiondays = tostring(var.snapshot_retention_days)
    resourcetypes         = join(",", var.resource_types)
    subscriptionids       = var.subscription_id
    auditstorageaccount   = azurerm_storage_account.audit.name
    auditcontainer        = azurerm_storage_container.audit.name
  }

  depends_on = [
    azurerm_role_assignment.cleanup,
    azurerm_role_assignment.audit_writer,
  ]
}
