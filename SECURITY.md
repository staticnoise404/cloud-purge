# Security policy

## Reporting a vulnerability

Please do not publish exploitable details in a public issue. Contact the repository owner privately through GitHub's security advisory feature, with a concise description, impact, reproduction steps, and any suggested mitigation.

## Current project boundaries

- The live executor (`azure/`) deletes real Azure resources, but only after human approval, a grace period and an evidence re-check. See [docs/safety-model.md](docs/safety-model.md).
- It authenticates with a managed identity. No credentials are stored in code or in the pipeline.
- `cloudpurge-approver` is a name in a tag, not a verified identity; the Azure Activity Log records who changed it.
- The Python simulator (`src/cloudpurge`) uses synthetic data only and cannot reach Azure.
- Do not commit credentials, `terraform.tfvars`, state files, personal data, or generated database/report files.

## Supported versions

Security fixes are currently applied to the latest development version on main.
