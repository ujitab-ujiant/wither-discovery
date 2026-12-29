# WITHER Discovery Engine — Stage A

## Purpose
Independent website discovery and infrastructure intelligence engine.
Collects evidence, correlates sources, maintains inventory, evaluates
website health, builds infrastructure topology, and detects security findings.

## Architecture
- `app/collectors/` — collector interfaces and fixture collectors.
- `app/core/` — discovery, identity, reconciliation, correlation, topology, health.
- `app/security/` — security collection, analysis, and rules.
- `app/storage/` — SQLite persistence.
- `fixtures/` — synthetic source data.
- `tests/` — automated regression tests.

## Current Capabilities
1. Website inventory discovery.
2. Website identity resolution.
3. Multi-source evidence collection.
4. Cross-source correlation and conflict detection.
5. Incomplete snapshot protection and deletion guard.
6. Infrastructure topology construction and persistence.
7. Independent health dimensions: detected, configured, running, reachable, verified.
8. Security finding lifecycle: open, resolved, reopened.
9. Persistent inventory, evidence, health, topology, and security records.

## Limitations
- Collectors currently use synthetic fixtures only.
- No production VPS or aaPanel access.
- Running and reachable remain UNKNOWN.
- Security checks are fixture-based.
- Production-grade identity guarantees need further work.
- No autonomous remediation.
- Hermes integration is not implemented.

## Run
From the project root:

```bash
python3 -m app.main
python3 -W error::ResourceWarning -m unittest discover -q

