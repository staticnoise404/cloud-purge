output "automation_account_name" {
  value = azurerm_automation_account.this.name
}

output "runbook_name" {
  value = azurerm_automation_runbook.cloudpurge.name
}

output "managed_identity_principal_id" {
  value = azurerm_automation_account.this.identity[0].principal_id
}

output "audit_log_location" {
  value = "${azurerm_storage_account.audit.name}/${azurerm_storage_container.audit.name}"
}

output "mode" {
  value = var.mode
}
