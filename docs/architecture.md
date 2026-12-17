# Schema and decisions

Phase 8 adds [persistent monitoring and graph projection](monitoring.md). Migration b8af015e5182 adds MonitorSchedule, MonitorRun and MonitorEvent. Each FastAPI worker polls the shared PostgreSQL schedule. An exclusive transaction advisory lock guards the due-time recheck, snapshot comparison and commit. The public feed and priority writers retain their own transaction locks. NetworkX projects a directed multigraph so technology evidence and dependency declarations can coexist between the same nodes. Both graph pages use the same Cytoscape component.

Phase 7 adds a manual [remediation queue](priorities.md). Migration a7e73b381c91 creates PriorityFinding. Stable identities distinguish component and advisory pairs, shadow assets, exposed non-production sites and observed-only API operations. One transaction serializes recalculation. Changed evidence or policy appends a hashed JSONB revision. Absent records become inactive. Workflow status lives outside the calculation history. Reclassification to affected reopens a previously non-affected item. The public intelligence series is read separately from replay data. The local assistant receives two bounded projections only on request and has no write path.

Phase 6 stores separate public and replay series in AdvisorySnapshot. A transaction lock serializes manual refreshes. Each snapshot stores the normalized feed, provider outcomes and derived changes. Migration f6d209fb115a adds IntelligenceAlert with a unique transition fingerprint, snapshot foreign key, immutable evidence payload and mutable review status. Change review calls the existing package decision code and the bounded Phase 5 demonstration graph. The optional local assistant receives only two snapshot excerpts on request. See [advisory change review](threats.md).

Phase 5 adds a [bounded fictional dependency graph](supply.md). Migration e5c6310ba524 adds SupplyRun, keyed by snapshot digest with a foreign key to Organisation. It reuses seeded asset IDs, the existing payment Dependency and synthetic provider organisations. Additional typed relationships and their source observations live inside immutable JSONB snapshots. A transaction lock serializes processing. Identical content returns the existing run without altering earlier evidence, owners or authorisation. The NetworkX projection is computed locally. Cytoscape.js renders one neighbourhood or selected path at a time.

Phase 4 adds [read-only local assistance](local-ai.md). The browser calls FastAPI, which reconstructs the existing decision from a synthetic record ID. The provider interface isolates Ollama on the Windows host. NumPy ranks local embeddings in memory. A Pydantic verifier checks model choices and citations before returning a separate recommendation. No model output is written to the database or passed to an assessment, interpreter or URL handler. No schema migration is required.

Phase 3B adds a [closed component comparison](components.md) alongside the original review. Both exercises reuse the Phase 3 tables. A pinned public catalogue occupies one AdvisorySnapshot, each unique CVE maps to an Advisory, and a component declaration links Evidence to Technology. The package URL identifies the ecosystem. Only matching component and advisory pairs receive an Applicability record and unverified review Finding. Selecting either workflow creates run history without changing authorisation or erasing earlier decisions.

Phase 3 adds a [bounded offline software review](software-review.md). The sync utility has no database dependency. Only the native utility initiates provider requests. The API reads the reference mount and stores public snapshots independently from synthetic observations. No review modifies authorised scope.

Phase 2 adds the [offline website and service catalogue](services.md). It joins the existing synthetic assets, stores immutable source observations in evidence and recalculates service and environment projections in a single transaction. It does not change ownership, tracking, lifecycle, assessment scopes or findings.

Phase 1 adds the independent discovery_run table and [offline observation pipeline](discovery.md). The initial schema and original seed projections below remain applicable to Phase 0 records. For discovered records the API calculates attribution from preserved fixture observations. Discovery never inserts assessment runs or authorisation grants.

## Console and classification

The API projects the existing synthetic records into separate inventory fields. For the fixed Synthetic Violet Bank workspace, that organisation is the first party and Synthetic Vendor is the third party. Unrecognised and absent owners remain unknown. Tracking is independent. The old legacy value is presented as lifecycle. Unrecognised environment values, including legacy, third-party and out-of-scope, appear as unknown. The original JSON remains unchanged. No schema migration was needed. The active assessment column reflects the unconditional Phase 0 denial, independent of scope membership.

The React shell owns navigation and health checks. Page components consume an abortable resource hook backed by the API service. Shared components handle tables, filtering, pagination, states, modal dialogs and evidence inspection. The console can start controlled local discovery, service catalogue imports and software reviews.

## Persistence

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
