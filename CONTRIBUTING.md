# Contributing

Thanks for taking an interest in CloudPurge.

## Before making a change

1. Open an issue describing the problem or proposed behavior.
2. Keep each change focused and explain the operational reason for it.
3. For resource policies, document exactly which Azure properties are used and what missing evidence means.

## Development

Use Python 3.11 or newer. Install the development dependencies and run:

```powershell
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check src tests
```

## Pull requests

Include a concise problem statement, implementation summary, test evidence, and documentation updates. Changes to safety rules, approval behavior, identity permissions, or destructive actions require explicit review. Do not include Azure credentials, real subscription identifiers, private inventory exports, local SQLite databases, or other customer data.
