variable "subscription_id" {
  description = "Subscription where CloudPurge is deployed and which it cleans."
  type        = string
}

variable "location" {
  description = "Azure region for the CloudPurge resources."
  type        = string
  default     = "centralindia"
}

variable "resource_group_name" {
  description = "Resource group that holds the CloudPurge resources."
  type        = string
  default     = "rg-cloudpurge"
}

variable "automation_account_name" {
  description = "Name of the Azure Automation Account."
  type        = string
  default     = "aa-cloudpurge"
}

variable "audit_storage_account_name" {
  description = "Globally unique storage account name for the audit log (3-24 lowercase letters and digits)."
  type        = string
}

variable "mode" {
  description = "Report = dry run, no changes. Enforce = tag candidates and delete approved ones."
  type        = string
  default     = "Report"

  validation {
    condition     = contains(["Report", "Enforce"], var.mode)
    error_message = "mode must be Report or Enforce."
  }
}

variable "require_approval" {
  description = "true = a human must approve each deletion with tags. false = delete automatically after the grace period."
  type        = bool
  default     = true
}

variable "grace_days" {
  description = "Days between approval (or detection, in auto mode) and deletion."
  type        = number
  default     = 3
}

variable "resource_types" {
  description = "Resource types to clean. Allowed: Disk, PublicIp, Nic, Nsg, Snapshot, EmptyResourceGroup."
  type        = list(string)
  default     = ["Disk", "PublicIp", "Nic"]

  validation {
    condition     = alltrue([for t in var.resource_types : contains(["Disk", "PublicIp", "Nic", "Nsg", "Snapshot", "EmptyResourceGroup"], t)])
    error_message = "Allowed values: Disk, PublicIp, Nic, Nsg, Snapshot, EmptyResourceGroup."
  }
}

variable "snapshot_retention_days" {
  description = "Snapshots older than this count as unused (only when Snapshot is in resource_types)."
  type        = number
  default     = 30
}

variable "schedule_time" {
  description = "Daily run time in HH:MM, India Standard Time."
  type        = string
  default     = "02:00"
}

variable "audit_retention_days" {
  description = "Days the audit log files are kept."
  type        = number
  default     = 365
}

variable "tags" {
  description = "Tags applied to the CloudPurge resources. The protect tag stops CloudPurge from cleaning itself."
  type        = map(string)
  default = {
    project            = "cloudpurge"
    managed_by         = "terraform"
    cloudpurge-protect = "true"
  }
}
