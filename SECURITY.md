# Security policy

## Reporting a vulnerability

Please do not publish exploitable details in a public issue. Contact the repository owner privately through GitHub's security advisory feature, with a concise description, impact, reproduction steps, and any suggested mitigation.

## Current security boundaries

- CloudPurge v0.2.0 performs read-only Azure Resource Graph discovery.
- No Azure resource delete operation is implemented.
- The CLI's approver name is operator-supplied and is not an authenticated identity assertion.
- The local SQLite event history is not tamper-proof and is intended for development.
- Do not commit credentials, subscription-specific inventory exports, database files, or personal/customer data.

## Supported versions

Security fixes are currently applied to the latest development version on main.
