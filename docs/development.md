# Development guide

## Local setup (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Useful commands

```powershell
python -m pytest
python -m ruff check src tests
python -m cloudpurge --help
python -m cloudpurge demo --input data/sample_inventory.json --output data/demo-report.json
python -m cloudpurge candidates
python -m cloudpurge approvals
python -m cloudpurge audit
```

## Design conventions

- Keep the project local and sample-data driven.
- Do not add Azure credentials, SDK clients, live subscription scanning, or cloud deployment.
- Keep policy decisions resource-specific and conservative.
- Treat missing properties as unknown, not as proof of non-use.
- Tie approvals to an evidence fingerprint. A changed snapshot must require a new review.
- Keep decision events in the audit event table.
- Add tests for expected behavior and fail-closed behavior.

## Pull request checklist

- [ ] Unit tests pass.
- [ ] Ruff passes.
- [ ] New policy rules include positive, negative, and missing-evidence tests.
- [ ] No secrets, personal data, or generated local database/report files are committed.
- [ ] Documentation describes changed behavior.
- [ ] No real Azure integration or destructive operation is introduced.
