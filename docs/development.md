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

- Keep the Python simulator local and sample-data driven: no Azure credentials or SDK clients in `src/`.
- Live Azure behavior belongs in `azure/runbooks` and `azure/terraform` only.
- Any new live rule must be conservative, documented in `docs/safety-model.md`, and default to opt-in.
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
- [ ] Runbook passes PSScriptAnalyzer and Terraform passes `terraform fmt` and `terraform validate`.
- [ ] Any change to deletion behavior is tested in `Report` mode first and documented in the safety model.
