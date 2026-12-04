# Changelog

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
