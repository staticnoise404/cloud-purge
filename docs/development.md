# Development guide

## Local setup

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

- Keep Azure SDK imports lazy so core tests run without Azure credentials or network access.
- Keep discovery read-only. Do not add deletion calls to the discovery client.
- Make policy decisions resource-specific and conservative.
- Treat a missing property as unknown, not as proof of non-use.
- Tie approvals to a stable evidence fingerprint. A changed snapshot must require a new review.
- Keep decision events in the audit event table; do not edit historical events as part of normal workflows.
- Add tests for both expected behavior and fail-closed behavior.

## Pull request checklist

- [ ] Unit tests pass.
- [ ] Ruff passes.
- [ ] New policy rules include positive, negative, and missing-evidence tests.
- [ ] No secrets or generated Azure inventory reports are committed.
- [ ] Documentation describes any changed safety behavior.
- [ ] No new destructive operation is introduced without a reviewed threat model and separate approval gate.
