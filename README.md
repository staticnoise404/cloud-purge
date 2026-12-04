# CloudPurge

**Approval-based Azure resource hygiene**  
*Discover. Analyse. Approve. Automate.*

CloudPurge is a safety-first Azure resource hygiene platform. It inventories Azure resources, applies conservative resource-specific checks, records explicit human review decisions, and keeps an auditable event history. The goal is to reduce waste without turning a cost-optimization tool into an infrastructure risk.

> **Current release: v0.2.0 — read-only discovery and manual review.** CloudPurge does not contain an Azure resource deletion operation. An approval is recorded for workflow development and is **not** a deletion authorization.

## Why CloudPurge exists

Unused cloud resources are easy to overlook. A detached managed disk may still hold recovery data; an unassociated public IP may be intentionally reserved; a network interface may belong to a managed service. Low utilization or missing relationships are signals to investigate, not proof that a resource is safe to remove.

CloudPurge separates discovery from decision-making:

1. Discover resources using Azure Resource Graph.
2. Evaluate only resource types with explicit policy rules.
3. Put potential candidates into a human review queue.
4. Require a named approver and change-ticket reference for every decision.
5. Enforce a grace period and approval expiry in the review register.
6. Invalidate a decision when inventory evidence changes.
7. Keep a timestamped event history for discovery and decisions.

## Current capabilities

| Capability | Status |
|---|---|
| Local sample inventory | Available |
| Azure Resource Graph inventory | Available; read-only |
| Resource Graph continuation paging | Available; incomplete results fail closed |
| Unattached managed-disk signal | Available; manual review only |
| Unassociated public-IP signal | Available; manual review only |
| NIC without VM association signal | Available; manual review only |
| Protection tags | Available |
| Manual approve/reject via CLI | Available |
| Grace period and approval expiry | Available in local review register |
| Cancel approval during grace period | Available |
| Evidence fingerprint and approval invalidation | Available |
| Local SQLite audit event history | Available |
| Azure Monitor usage analysis | Planned |
| Authenticated web approval portal | Planned |
| Azure Functions orchestration | Planned |
| Azure deletion executor | **Not implemented** |

A NEEDS_REVIEW result means investigate this resource. It never means safe to delete. Unsupported types are marked NOT_EVALUATED; missing evidence never becomes a candidate.

## Architecture

    Azure Subscription
            |
            v
    Azure Resource Graph (read-only)
            |
      Complete inventory
    (continuation paging)
            |
            v
    Resource normalization
            |
            v
    Resource-specific policy
       /       |       \
    PROTECTED IN_USE NOT_EVALUATED
            |
       NEEDS_REVIEW
            |
            v
    SQLite review register
            |
    Human approve / reject
            |
    Grace period + expiry
            |
    Evidence-change invalidation
            |
            v
    Local audit event history

No deletion executor is present in v0.2.0.

See docs/architecture.md and docs/safety-model.md for implementation details and planned controls.

## Repository layout

- `config/`: example settings
- `data/`: synthetic sample inventory
- `docs/`: architecture, development, and safety model
- `src/cloudpurge/`: Python package and command-line interface
- `tests/`: policy, inventory, model, and approval tests
- `azure-pipelines.yml`: Azure DevOps CI pipeline

## Requirements

- Python 3.11 or newer
- Git
- Azure CLI only for live Azure inventory
- An Azure identity with read-only access to the selected subscription and permission to query Azure Resource Graph

The local demo, policy engine, approval register, and tests use the Python standard library. Azure dependencies are optional and imported only by the live scanner.

## Windows PowerShell setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Run the tests and lint checks:

```powershell
python -m pytest
python -m ruff check src tests
```

## Try CloudPurge without Azure

The sample inventory is synthetic. It does not connect to Azure or modify cloud resources.

```powershell
python -m cloudpurge demo --input data/sample_inventory.json --output data/demo-report.json
python -m cloudpurge candidates
python -m cloudpurge approvals
python -m cloudpurge audit
```

The local database defaults to `data/cloudpurge.db`. Change it per command with `--database` or globally for the process with `CLOUDPURGE_DATABASE_PATH`. Generated reports and the SQLite database are excluded by `.gitignore`.

## Scan an Azure subscription (read-only)

Install optional Azure dependencies:

```powershell
python -m pip install -e ".[azure]"
```

Authenticate and confirm the subscription:

```powershell
az login
az account show
```

Set the target subscription ID explicitly:

```powershell
$env:AZURE_SUBSCRIPTION_ID = "YOUR-SUBSCRIPTION-ID"
```

Run the read-only scan:

```powershell
python -m cloudpurge scan --subscription-id $env:AZURE_SUBSCRIPTION_ID --output data/inventory-report.json
```

The query pages through Azure Resource Graph results. If Azure reports truncation without a continuation token, CloudPurge stops rather than assessing a partial inventory.

## Manual review workflow

List candidates and copy the exact Azure resource ID:

```powershell
python -m cloudpurge candidates
```

Approve a candidate only after independently checking the owner, business purpose, dependencies, locks, backups and retention requirements, and change window:

```powershell
python -m cloudpurge decide --resource-id "/subscriptions/.../providers/Microsoft.Compute/disks/example" --decision approve --approver "Your Name" --ticket "CHG-12345" --grace-hours 72 --expiry-days 7
```

Reject a candidate:

```powershell
python -m cloudpurge decide --resource-id "/subscriptions/.../providers/Microsoft.Compute/disks/example" --decision reject --approver "Your Name" --ticket "CHG-12346"
```

Cancel an approval before its grace period ends:

```powershell
python -m cloudpurge cancel --resource-id "/subscriptions/.../providers/..." --actor "Your Name" --reason "Change window withdrawn"
```

Inspect the event history:

```powershell
python -m cloudpurge audit --resource-id "/subscriptions/.../providers/..."
```

The `--approver` value is a local operator attestation in this CLI release; it is not an authenticated Entra ID identity. Production approval must move to an authenticated service before any destructive automation is considered.

## Candidate signals in v0.2.0

| Resource type | Signal | Assessment | Manual checks still required |
|---|---|---|---|
| Managed disk | `properties.diskState == Unattached` | NEEDS_REVIEW | Backup, retention, recovery, owner, restore requirements |
| Public IP | `properties.ipConfiguration == null` | NEEDS_REVIEW | Load balancers, gateways, NAT, reservations, service references |
| Network interface | `properties.virtualMachine == null` | NEEDS_REVIEW | VM scale sets, managed services, IP configurations, service references |
| Other types | No explicit policy | NOT_EVALUATED | Resource-specific checks must be implemented first |

Protection tags (case-insensitive keys and values):

- `cloudpurge-exclude=true`
- `cloudpurge-protect=true`

Values `true`, `yes`, and `1` are treated as enabled. Protection tags supplement—not replace—Azure locks, deny assignments, policy, relationship checks, and business-owner review.

## Quality checks

The Azure DevOps pipeline runs on pushes to `main` and `feature/*`, and on pull requests targeting `main`. It installs the package, executes unit tests, runs Ruff, and performs the safe sample-inventory smoke test. No Azure credentials or live subscription are required by CI.

## Roadmap

1. Expand inventory schemas and resource-specific relationship checks.
2. Add Azure Monitor metrics with explicit per-type measurement windows.
3. Introduce a dependency graph and ownership metadata.
4. Replace local CLI attestation with an Entra ID-authenticated approval service.
5. Add approval expiry notifications, cancellation workflow, and durable audit storage.
6. Add fresh pre-action resource revalidation and a separate execution identity.
7. Add Azure Functions orchestration and a controlled deletion executor behind a deployment and policy gate.
8. Add Terraform infrastructure and Azure DevOps deployment stages.

## Security posture

- Discovery is read-only.
- No delete command, SDK delete call, or delete permission is used in this release.
- Manual approval is mandatory in the design; the current CLI captures an operator-supplied name and ticket reference only.
- Approval is tied to a fingerprint of the inventory evidence. Changed evidence invalidates the decision and returns the resource to review.
- Missing data, unsupported types, paging errors, and ambiguous relationships fail closed.
- Never commit Azure credentials, `.env` files, generated inventory reports, or the local database.

Read [SECURITY.md](SECURITY.md) before reporting a security issue.

## Author

**Rishi Raj Yadav**  
Azure Cloud & DevOps Engineer  
GitHub: [@staticnoise404](https://github.com/staticnoise404)
