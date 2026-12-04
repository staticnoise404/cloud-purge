# Security policy

## Reporting a vulnerability

Please do not publish exploitable details in a public issue. Contact the repository owner privately through GitHub's security advisory feature, with a concise description, impact, reproduction steps, and any suggested mitigation.

## Current project boundaries

- CloudPurge is a local portfolio simulation using synthetic data.
- It does not connect to Azure or other cloud subscriptions.
- It contains no cloud credentials, live discovery client, or resource deletion operation.
- The CLI approver name is operator-supplied and is not an authenticated identity assertion.
- The local SQLite event history is not tamper-proof.
- Do not commit credentials, personal data, or generated local database/report files.

## Supported versions

Security fixes are currently applied to the latest development version on main.
