# Changelog

## [0.4.0] - 2026-12-05

### Added
- Live executor: Azure Automation runbook `Invoke-CloudPurge` (PowerShell 7.2) that finds unused disks, public IPs and NICs, with opt-in NSGs, old snapshots and empty resource groups.
- Tag-based human approval (`cloudpurge-decision`, `cloudpurge-approver`, `cloudpurge-ticket`), grace period, evidence re-check before deletion, and automatic approval reset when a resource is used again.
- JSON audit log per run, written with the managed identity to a versioned storage container.
- Terraform for the Automation Account, managed identity, RBAC, audit storage, runbook and daily schedule.
- Pipeline stages for runbook lint, Terraform validate, Checkov, plan and approval-gated apply.

### Changed
- The Python package is now the offline simulator and rule test bench for the live executor.
- README, architecture, safety model, security policy and workflow diagram describe the live workflow.

### Safety
- Report (dry-run) mode and required approval are the defaults. Protection tags on a resource or resource group always win.

## [0.3.0] - 2026-12-05

### Changed
- Re-scoped CloudPurge as a local, synthetic-data portfolio simulation.
- Removed live Azure Resource Graph scanning and Azure SDK dependencies.
- Removed the Azure scan CLI command and documented Azure subscription workflows.
- Updated README, architecture, safety model, development guide, and example settings to make the no-Azure boundary explicit.

### Safety
- No Azure connection, deployment, or resource deletion is part of this project.

## [0.2.0] - 2026-12-04

### Added
- Inventory fingerprinting so changes to assessed evidence invalidate an existing decision.
- Append-only application-level audit events for discovery, decisions, cancellations, and evidence resets.
- Approval cancellation during the grace period.
- Dynamic approval expiry and ready-for-revalidation status calculation.
- CLI database selection, audit command, cancellation command, and python -m cloudpurge entry point.
- Expanded unit tests and CI smoke-test pipeline.
- Security, development, and contribution documentation.

### Safety
- No Azure delete operation is present. Approval does not authorize deletion.
