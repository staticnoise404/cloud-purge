# Changelog

## [0.2.0] - 2026-12-04

### Added
- Azure Resource Graph continuation-token paging with fail-closed handling for incomplete results.
- Inventory fingerprinting so changes to assessed evidence invalidate an existing decision.
- Append-only application-level audit events for discovery, decisions, cancellations, and evidence resets.
- Approval cancellation during the grace period.
- Dynamic approval expiry and ready-for-revalidation status calculation.
- CLI database selection, audit command, cancellation command, and python -m cloudpurge entry point.
- Expanded unit tests and Azure DevOps smoke-test pipeline.
- Security, development, and contribution documentation.

### Changed
- Inventory scans now persist every assessment state, not only review candidates.
- Project metadata and Python tooling configuration updated.

### Safety
- No Azure delete operation is present. Approval does not authorize deletion.

## [0.1.0] - 2026-12-04

### Added
- Initial read-only inventory and candidate assessment starter.
- SQLite manual decision register.
- Sample inventory, documentation, and Azure DevOps test pipeline.
