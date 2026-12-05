# CloudPurge

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=20&pause=900&color=58A6FF&center=true&vCenter=true&width=760&lines=Discover+synthetic+resources;Assess+with+conservative+rules;Request+human+approval;Record+every+decision" alt="CloudPurge workflow: discover, assess, review, audit" />
</p>

<p align="center">
  <strong>Approval-based Azure resource cleanup simulation</strong><br/>
  <em>Discover. Analyse. Approve. Audit.</em>
</p>

CloudPurge is a portfolio project that demonstrates how a safe cloud-resource cleanup workflow can be designed. It uses **synthetic Azure-style resource records only**. It does not connect to Azure, require a subscription, deploy infrastructure, or delete real resources.

> **Portfolio-only scope:** all discovery data is simulated locally. There is no Azure SDK, credential flow, live scanner, or deletion executor in this project.

## Why this project exists

Cloud waste often comes from resources that appear unused but may still have business value. CloudPurge demonstrates a cautious workflow that separates detection from human decision-making.

## Workflow

1. Load a synthetic inventory from a local JSON file.
2. Normalize resource records.
3. Apply conservative, resource-specific assessment rules.
4. Place possible cleanup candidates into a review queue.
5. Record a manual approve or reject decision with a demo ticket reference.
6. Enforce a grace period and approval expiry in the local workflow.
7. Record discovery, decisions, cancellations, and evidence changes in a local SQLite event history.

**No approval = No deletion.** In this portfolio build, deletion is not implemented at all—even after approval.

## Current features

| Feature | Status |
|---|---|
| Synthetic Azure-style inventory | Implemented |
| Resource assessment rules | Implemented |
| Protected-resource tags | Implemented |
| Manual approve/reject workflow | Implemented |
| Grace period and approval expiry | Implemented |
| Approval cancellation | Implemented |
| Evidence fingerprint and decision invalidation | Implemented |
| Local SQLite review register and audit history | Implemented |
| CLI demo and reports | Implemented |
| Automated unit tests and CI pipeline | Included |
| Live Azure connection | **Out of scope** |
| Azure deployment or hosting | **Out of scope** |
| Resource deletion | **Not implemented** |

A `NEEDS_REVIEW` result is only a simulated signal for human investigation. It never means a resource is safe to delete. Unsupported resource types or missing evidence are marked `NOT_EVALUATED`.

## Architecture

The animated workflow below shows the complete local-only lifecycle, including the safe branches for protected or unknown resources, explicit human review, the grace period, evidence re-check, and audit history.

<p align="center">
  <img src="assets/cloudpurge-workflow.svg" alt="CloudPurge animated workflow: synthetic inventory, normalization, conservative assessment, human approval, grace period, evidence re-check and local audit history" width="100%"/>
</p>

<p align="center">
  <strong>SYNTHETIC DATA ONLY · NO AZURE CONNECTION · NO DELETE EXECUTOR</strong>
</p>

See [docs/architecture.md](docs/architecture.md) and [docs/safety-model.md](docs/safety-model.md).

## Repository layout

- `data/`: synthetic sample inventory
- `docs/`: architecture, development, and safety model
- `src/cloudpurge/`: Python domain logic, CLI, and FastAPI web application
- `src/cloudpurge/web/templates/` and `static/`: dashboard presentation
- `tests/`: automated tests
- `azure-pipelines.yml`: CI pipeline for tests, linting, and the local demo

## Requirements

- Python 3.11 or newer
- Git

No Azure account, Azure CLI, credentials, cloud services, or paid infrastructure are required.

## Web dashboard (local)

Install the application and development dependencies, then start the local web server:

```powershell
python -m pip install -e ".[dev]"
python -m uvicorn cloudpurge.web.app:app --reload
```

Open `http://127.0.0.1:8000`. The first dashboard slice is read-only: it displays the checked-in synthetic inventory and the existing conservative policy assessments. The JSON summary is available at `/api/v1/dashboard`, and `/health` reports the local simulation mode.

To point the dashboard at another local JSON inventory, set `CLOUDPURGE_INVENTORY_PATH` before starting the server. The file must contain synthetic Azure-style records; do not use subscription exports or secrets.

## Run locally (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Run tests and lint:

```powershell
python -m pytest
python -m ruff check src tests
```

Run the sample simulation:

```powershell
python -m cloudpurge demo --input data/sample_inventory.json --output data/demo-report.json
python -m cloudpurge candidates
python -m cloudpurge approvals
python -m cloudpurge audit
```

Approve or reject a simulated candidate:

```powershell
python -m cloudpurge decide --resource-id "/subscriptions/demo-sub/resourceGroups/lab-rg/providers/Microsoft.Compute/disks/orphan-disk-01" --decision approve --approver "Demo Reviewer" --ticket "DEMO-1001"
```

The approval is only a workflow demonstration. It cannot trigger an Azure action.

The local database defaults to `data/cloudpurge.db`. Generated reports and databases are excluded by `.gitignore`.

## Safety boundaries

- The inventory is synthetic and stored in the repository.
- The application has no Azure SDK dependencies or credential handling.
- The application cannot query or modify an Azure subscription.
- The CLI has no scan or delete command.
- Approval is a local demonstration, not authenticated production authorization.
- SQLite audit history is for demonstration and is not tamper-proof.

## Roadmap

1. Improve the local demonstration experience and reporting.
2. Add a small web dashboard for simulated inventory and approvals.
3. Improve test coverage and CI quality gates.
4. Document design trade-offs and threat-model decisions.

Live Azure integration, Azure deployment, and real deletion are intentionally excluded from this portfolio project's scope.

## Author

**Rishi Raj Yadav**  
Azure Cloud & DevOps Engineer  
[GitHub @staticnoise404](https://github.com/staticnoise404)
