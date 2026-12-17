# Website and API inventory

## Reproduce locally

Use the root README setup to create .env, start Compose and seed the original seven assets. The API runs Alembic on startup. The following PowerShell commands run from the repository root.

~~~powershell
docker compose up -d --build
docker compose exec -T api alembic current
docker compose exec -T api alembic check
docker compose exec -T api python seed.py
$api = 'http://127.0.0.1:8000'
Invoke-RestMethod "$api/inventory/runs" -Method Post -ContentType application/json -Body '{"fixture":"services-v1"}'
Invoke-RestMethod "$api/inventory/findings"
docker compose exec -T api python -m pytest -q
docker compose exec -T web npm run build
~~~

The local API selects two fixed files from the read-only synthetic mount. No request can specify a path, document, URL or target. The unauthenticated localhost service is for a trusted development machine only. Nothing is fetched from imported documents. Browser tests use installed Chrome and the seeded database, regenerate screenshots and create import history. To reproduce the separate benchmark, use the local PostgreSQL service and the Python environment described in the README.

~~~powershell
Set-Location frontend
npm.cmd ci
npx.cmd playwright test --workers=1
Set-Location ../backend
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\.venv\Scripts\python.exe evaluate_services.py
~~~

## Inputs and validation

The accepted profile is deliberately small. These are UTF-8 JSONL envelopes, not a general document upload service or a complete standards validator. Files are limited to 300,000 bytes each and records to 24,000 bytes. Each row specifies synthetic true, at with timezone, host matching an existing synthetic .example asset, name and source. Unknown envelope fields, malformed records, duplicate JSON keys, external reference keys and invalid identities are rejected. Row errors include source filename and line number.

| Source | Accepted local representation |
|---|---|
| website or approved | Service name plus optional environment declaration, tier, description, documented flag and exposure (internal, external or unknown) |
| openapi | Inline JSON OpenAPI 3.x paths with responses and optional components.securitySchemes |
| swagger | Inline Swagger 2.0 paths with responses and optional securityDefinitions |
| wsdl | WSDL 1.1 definitions with named portType operations. DefusedXML forbids DTDs, entities and external access. Imports and includes are rejected |
| graphql | GraphQL SDL validated locally using graphql-core. Query, mutation and subscription root fields are collected without introspection or resolvers |
| gateway | Separate sanitised export with protocol, operation and optional authentication declaration |

The website and document envelopes live in [catalog.jsonl](../datasets/synthetic/catalog.jsonl). Only [catalog.gateway.jsonl](../datasets/synthetic/catalog.gateway.jsonl) supplies observed operations. API rows carry a version and a relative base path. The display URL combines the fictional HTTPS origin and base path. REST document titles and versions must match the envelope. This profile excludes remote resolution, YAML, multi-server selection, overloaded SOAP operations and interpretation of application-specific GraphQL directives. XML bindings and other source details remain in evidence.

## Persistence and classification

Migration a2291af19660 follows 844e0723811d. It preserves original assets, ownership, evidence and authorisation. A transaction-level lock serialises the catalogue import with Phase 1 imports. Valid rows persist in evidence with a source, UTC observation time and provenance composed of the filename and canonical JSON SHA-256 digest. Replaying identical rows reuses the same records. Changes create additional observations. The application rebuilds derived records from accumulated evidence rather than deleting historical rows.

| Table | Key and content |
|---|---|
| inventory_run | UUID, creation time, outcome, input and duplicate counts, added evidence and errors |
| environment_result | One per asset, containing decision, signals, evidence UUIDs, confidence, conflicts and missing information |
| website | Asset and website name, latest business service, source, documentation and exposure plus first and last timestamps and evidence references |
| service_api | Asset, protocol, relative base and service name |
| api_operation | API and operation identity, comparison status, metadata and supporting records |

Exact environment tokens cover production, UAT, QA, development, testing and sandbox. Original inventory, approved and website declarations are strong. Conflicting declarations or a contradictory tier yield Unknown. An explicit declaration outranks weak hostname or description hints, with disagreement retained. Without a declaration, at least two of hostname, description and service tier must agree with no competing signals. Absence of signals yields Unknown. Confidence is qualitative. Process inventory again after adding assets. Exposure reflects only the latest website export. External non-production requires explicit external exposure and a known non-production class. No exposure is inferred for an unknown environment.

## Comparison semantics

REST identity combines HTTP verb and path. SOAP uses operation name and GraphQL uses root kind plus field name. Versions remain attributes so divergent versions can be compared. A match means both sources contain the same operation, even if individual metadata fields disagree. Documented-only, observed-only, version differences and authentication differences are review items. No vulnerability findings are created.

Operation security overrides global security, including an empty array. A missing declaration is displayed as **Not documented**. An explicit empty array means **none** in the document. A group combines schemes with AND, alternative groups use OR and an empty group permits an anonymous alternative. A gateway declaration matching an allowed alternative is accepted. Missing declarations do not cause a mismatch. Scopes and original scheme definitions remain in raw evidence. The comparison concerns mechanism names only. Runtime authentication is always **Unknown**. Accumulated historical versions may require manual review. See the [HTTP API table](../README.md#http-api) and the live /docs schema for routes and validation.

## Held-out benchmark

The runner creates a transaction-local PostgreSQL schema, sets up fictional host identities from the website fixture, processes [documents](../evaluation/services.jsonl) and the [gateway export](../evaluation/services.gateway.jsonl), reads projections and replays the import. It loads the [hand-authored labels](../datasets/ground_truth/services.json) after prediction. The schema is rolled back. The original Phase 1 report remains separate.

The [recorded result](../evaluation/services-results.json) contains 24 rows, one malformed gateway record, one repeated record, 22 distinct evidence records, nine websites, five APIs and 12 operations. The first import and projection read took 204.13 ms on this run. Timing excludes setup, replay and scoring.

| Environment | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Production | 1 | 100% | 100% | 100% |
| UAT | 1 | 100% | 100% | 100% |
| QA | 1 | 100% | 100% | 100% |
| Development | 1 | 100% | 100% | 100% |
| Testing | 1 | 100% | 100% | 100% |
| Sandbox | 2 | 100% | 50% | 66.67% |
| Unknown | 2 | 66.67% | 100% | 80% |
| Macro average | 9 | 95.24% | 92.86% | 92.38% |

The isolated.orbit.example sandbox had only a tier signal and was classified Unknown. This was the sole environment error. Metrics use one-vs-rest scores averaged equally across seven labels. Operation evaluation uses unique service name and operation pairs in this fixture. All 12 were retrieved and all three observed-only operations matched the labels, giving 100% precision and recall on both tasks. Authentication labels matched 12/12, including absent declarations. Evidence completeness was 12/12, requiring linked evidence with the matching asset, provenance and expected source count. Replay added zero evidence and zero operations.

The benchmark is tiny, shares format conventions with development data and has no independent human sign-off. It does not measure general provider compatibility, runtime access, real exposure or banking performance. Measurements depend on the development machine.
