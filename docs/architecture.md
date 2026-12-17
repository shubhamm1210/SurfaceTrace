# Schema and decisions

A single API owns persistence. Migration 13b6cb1560b0 creates seven tables. Each has an application-generated UUID primary key, a database creation timestamp with time zone and a required synthetic flag. Connections use UTC. PostgreSQL enforces foreign keys and unique constraints.

| Table | Meaning and constraints |
|---|---|
| organisation | Unique name for an owner or scope holder |
| asset | Unique hostname, environment, tracking flag and nullable indexed owner FK |
| dependency | Unique directed consumer and provider asset pair, no self-links |
| authorised_scope | Unique organisation and asset pair, start inclusive, expiry exclusive, revocation defaults to true |
| evidence | Indexed asset FK and observation time, type, source, provenance and JSONB snapshot. Source and provenance form the import key |
| scan_run | Reserved lifecycle record referencing scope, with constrained status |
| finding | Separate interpretation linked to evidence and optionally a run. Verification defaults to false |

Ownership and dependency edges never confer permission. The seed links the production site to a vendor and creates no grants. Even an unexpired matching synthetic grant cannot enable execution in Phase 0. No executor exists.

The server reads datasets/synthetic/bank.json locally. Clients select a known synthetic asset and version. They cannot supply observations, URLs or classifications. The fixed UTC observation time is fictional. Repeated imports use PostgreSQL conflict handling and preserve the first snapshot. Publish changed observations with a new provenance version. No API mutates evidence. Database administrators still have write access, so this is not a tamper-proof archive.

Pytest uses a unique transaction-local schema per case and rolls it back. Alembic checks the migrated development schema separately. For future reviewed schema changes, run `alembic revision --autogenerate -m description` from backend with the virtual environment active, inspect both directions, then apply `alembic upgrade head` and run `alembic check`. Never run migrations against an unreviewed target.
