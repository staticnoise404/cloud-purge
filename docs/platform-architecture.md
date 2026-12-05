# CloudPurge Platform Architecture

## Decision

CloudPurge will evolve from a command-line-only demonstration into a local-first web application. The CLI remains available for repeatable demos and CI smoke tests, while the web application becomes the primary user experience.

### Selected stack

- **Backend:** FastAPI for HTTP endpoints and application startup.
- **Web interface:** Jinja2-rendered pages with lightweight browser JavaScript and CSS. No separate Node.js build chain is required.
- **Application services:** Python services that coordinate inventory loading, assessment, candidate review, approvals, and reporting.
- **Domain logic:** Existing typed resource models and conservative policy rules, kept independent of HTTP and persistence.
- **Persistence:** SQLite for the local candidate register and append-only audit events.
- **Quality:** pytest for unit and integration tests; Ruff for linting; CI runs without cloud credentials or services.

This stack keeps the application understandable, testable, inexpensive to run, and easy to demonstrate on a developer workstation.

## Target structure

```text
src/cloudpurge/
├── __main__.py
├── cli.py
├── models.py                 # Domain resource and assessment models
├── policy.py                 # Conservative, side-effect-free policy rules
├── approvals.py              # Existing SQLite review store (refactor boundary)
├── services/
│   ├── inventory_service.py  # Load and normalize synthetic inventory
│   ├── assessment_service.py# Coordinate policy evaluation
│   └── review_service.py     # Candidate and approval use cases
└── web/
    ├── app.py                # FastAPI application factory
    ├── dependencies.py       # Service construction and configuration
    ├── routes/
    │   ├── dashboard.py
    │   ├── inventory.py
    │   ├── candidates.py
    │   └── audit.py
    ├── templates/
    └── static/
        ├── css/
        └── js/

tests/
├── unit/
├── integration/
└── web/
```

The structure is a target, not a claim that these modules already exist. Existing modules will be migrated only when a tested replacement is ready.

## Request and data flow

1. A user opens the local dashboard.
2. The web layer calls an application service; routes do not contain policy or database logic.
3. The inventory service loads repository-owned synthetic JSON records.
4. The assessment service normalizes records and invokes the existing conservative policy engine.
5. The review service persists candidate state and human decisions through the SQLite store.
6. The dashboard reads summaries and audit events from application services.
7. Tests verify domain rules, service behavior, HTTP responses, and safety boundaries.

## Core engineering rules

- Domain policy must not import FastAPI, templates, or SQLite.
- HTTP routes must remain thin; business rules belong in services/domain modules.
- Database access must be parameterized and isolated behind the persistence boundary.
- Inventory evidence changes must continue to invalidate stale approval decisions.
- Audit events must record decisions and state transitions; the UI must never silently mutate them.
- Missing or ambiguous evidence must remain `NOT_EVALUATED`, never become a cleanup candidate by default.
- No endpoint, service, command, or background task may delete resources.

## Safety and operating model

CloudPurge remains a local portfolio simulation:

- Only checked-in synthetic Azure-style records are used.
- No Azure SDK, credentials, subscription discovery, Azure Resource Graph, deployment, or hosted cloud services.
- Approval records a simulated human decision only.
- The grace period and evidence re-check are workflow simulations.
- There is no deletion executor, including after approval.
- The local SQLite audit log is demonstrative and is not represented as tamper-proof production evidence.

## Delivery sequence

1. Establish this architecture boundary and preserve the current CLI behavior.
2. Add application services around inventory and assessment, with tests.
3. Expose read-only dashboard and API views for inventory, assessments, and audit history.
4. Add explicit approval/rejection actions with validation and tests.
5. Add dashboard summaries, filtering, and clear safety-state presentation.
6. Harden CI, documentation, and local developer setup.

Each stage will be delivered as a reviewable pull request. The existing `main` branch remains unchanged until the owner reviews and merges a PR.
