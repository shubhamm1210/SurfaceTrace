# SurfaceTrace · Phase 9C local AI reliability

AI-BUGS · Shubham Kumar (team leader) and Kundan Saw · AUreka 2026

A local synthetic asset inventory and attribution console. React and Vite call a FastAPI application backed by PostgreSQL 16, SQLAlchemy 2 and Alembic. All asset observations are fictional. The software review uses a separate public advisory snapshot. The optional AI service runs on the host CPU. There is no network discovery, active assessment or paid API.

## Initialize an offline demonstration

See the [Phase 9C console review and Windows verification steps](docs/phase9c-console.md) for browser screenshots, measured build sizes and isolated Compose checks.

Use a fresh PostgreSQL database and the setup steps below. From the backend directory with the Python dependencies and database settings configured, run the following commands.

~~~powershell
python -m alembic upgrade head
python initialize.py --demo
python -m alembic check
~~~

The explicit demonstration seeds fictional identities, processes discovery and services, compares component inventory, saves supply dependencies and criticality, loads cached public history, calculates priorities and runs one local monitoring cycle. It leaves scheduling, provider sync and active assessment disabled on a fresh installation. For an empty workspace, apply only the migration.

Each completed stage commits independently. Discovery reports the deliberately invalid value on line 23. Other discovery failures stop initialization. Correct the reported prerequisite and rerun the same command. Repeated imports retain run history and reuse existing evidence. Legacy supply snapshots lack inventory provenance and must be reprocessed. See the [integration verification report](evaluation/phase9b-integration.md).

## Monitoring and relationships

Seed the workspace and process the earlier local inventories first. In [Continuous Monitoring](http://127.0.0.1:5173/monitoring), choose **Run locally** to save a baseline. **Controlled replay** is an isolated exercise. Scheduling and public synchronisation default to off. Open [Attack Surface Graph](http://127.0.0.1:5173/graph) to inspect evidence and service paths. See [operation, verification and limitations](docs/monitoring.md).

## Risk prioritisation

After seeding the original inventory, process discovery, service inventory, component inventory, supply chain and public advisory history for full context. Open [Risk Prioritisation](http://127.0.0.1:5173/priorities) and select **Calculate priorities**. Repeat after changing local evidence. Inspect a row for the policy inputs, service paths, evidence gaps, remediation and analyst workflow. See [policy and benchmark](docs/priorities.md).

## Threat intelligence

Open [Threat Intelligence](http://127.0.0.1:5173/threats). **Load cache** initializes the offline history in a new database. **Sync providers** explicitly retrieves the approved public metadata. **Controlled replay** opens a separate synthetic exercise. Inspect Changes or acknowledge an alert in Alerts. See [method, limits and verification](docs/threats.md).

## Third-party review

After seeding and comparing component inventory, open [Third-Party Risks](http://127.0.0.1:5173/vendors) and choose **Process supply chain**. Select a provider to inspect declarations or open **Impact** and choose **Highlight path**. In **Graph**, search for a node and select it to inspect its connections. See [scope and measurements](docs/supply.md).

## Local AI assistance

See the [Phase 9C verification guide](docs/phase9c-ai-reliability.md) and [measured evaluation](evaluation/phase9c/README.md). The application keeps deterministic decisions authoritative. An analyst can request independent local interpretations, inspect conflicting evidence, and review score contributions and dependency paths even when generation fails.

With the existing loopback Ollama service available, run the following from the repository root. Reports go to a new ignored directory. Use `-BaselineOnly` to skip inference.

~~~powershell
.\scripts\evaluate-phase9c.ps1
~~~

Follow [Windows setup and evaluation](docs/local-ai.md) to start Ollama. With Compose running and fixtures loaded, open an asset, website, technology or advisory and choose **Explain** for the relevant decision. Use **Search local evidence** on Technologies or Vulnerabilities for semantic retrieval. Engine decisions remain available without Ollama. See the [separate Phase 4 results](evaluation/ai-results.json).

## Offline inventory comparison

After seeding the original assets, select **Compare inventory** in [Technology Inventory](http://127.0.0.1:5173/technologies) or [Vulnerabilities](http://127.0.0.1:5173/vulnerabilities). This processes nine fictional component records against a pinned catalogue of 20 historical public advisories. No asset data leaves the application. Both pages show the most recent run. **Run local review** switches back to the original single-advisory exercise.

~~~powershell
$api = 'http://127.0.0.1:8000/intelligence'
Invoke-RestMethod "$api/runs" -Method Post -ContentType application/json -Body '{"fixture":"components-v1"}'
Invoke-RestMethod "$api/catalogue"
Invoke-RestMethod "$api/vulnerabilities"
~~~

See [Phase 3B formats, scoring and reproduction](docs/components.md) and the [new measured report](evaluation/components-results.json). The earlier reports remain separate.

## Original offline software review

After the Compose setup and seed below, open [Technology Inventory](http://127.0.0.1:5173/technologies) or [Vulnerabilities](http://127.0.0.1:5173/vulnerabilities) and select **Run local review**. The exercise processes a pinned fixture and one assigned public advisory. It never scans assets or discovers CVEs against an arbitrary inventory. All decisions relate to fictional systems.

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/intelligence/runs -Method Post -ContentType application/json -Body '{"fixture":"software-lab-v1"}'
Invoke-RestMethod http://127.0.0.1:8000/intelligence/status
~~~

See [public sources, offline operation, optional refresh, coverage and measured baselines](docs/software-review.md). This product uses data from the NVD API but is not endorsed or certified by the NVD.

## Website and API inventory

After seeding the original assets, open [Website Inventory](http://127.0.0.1:5173/websites) or [API Inventory](http://127.0.0.1:5173/apis) and select **Process inventory**. Run it again after adding assets to refresh environment explanations. The service catalogue has its own import and evaluation. No endpoint is contacted. See [formats, decisions and measured results](docs/services.md).

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/inventory/runs -Method Post -ContentType application/json -Body '{"fixture":"services-v1"}'
Invoke-RestMethod 'http://127.0.0.1:8000/inventory/operations?protocol=REST'
~~~

## Controlled discovery import

After setup, open [Infrastructure](http://127.0.0.1:5173/infrastructure) and select **Run discovery**. Inspect [Discovery History](http://127.0.0.1:5173/discovery). The demonstration deliberately includes a missing value on line 23, so a partial result is expected. Replaying it records a new run without duplicating evidence. Open a row to compare classifications with original evidence. See [formats, rules and evaluation](docs/discovery.md).

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/discovery/runs -Method Post -ContentType application/json -Body '{"fixture":"violet-v1"}'
Invoke-RestMethod 'http://127.0.0.1:8000/assets?shadow=true'
~~~

## Console

Open the [overview](http://127.0.0.1:5173/), [asset inventory](http://127.0.0.1:5173/assets) or [evidence explorer](http://127.0.0.1:5173/evidence). Select a hostname to inspect the record. The asset summary covers the whole workspace even when filters narrow the table. At phone widths, select a record to see fields omitted from the compact table.

See [desktop and mobile captures](docs/screenshots). React Router handles navigation, TanStack Table manages sorting and pagination, and Lucide supplies the icons. The font is served locally. Later modules have informational routes only.

## Windows PowerShell 5.1

Run from the repository root with Docker Desktop running in Linux container mode. On first setup only, generate an ignored .env with a random password. The script refuses to overwrite an existing file.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\configure.ps1
~~~

### Compose

~~~powershell
docker compose up -d --build
docker compose ps
docker compose exec -T api alembic upgrade head
docker compose exec -T api python initialize.py --demo
docker compose exec -T api alembic check
docker compose exec -T api python -m pytest -q
docker compose exec -T web npm run build
Invoke-RestMethod http://127.0.0.1:8000/health/db
~~~

The API waits for PostgreSQL and upgrades on startup. The explicit upgrade above is safe to repeat. If startup is still underway, check `docker compose logs api`. Open [inventory](http://127.0.0.1:5173) and [Swagger UI](http://127.0.0.1:8000/docs). Refresh after seeding. Rebuild after source changes. Use `docker compose down` to stop services and retain the named pgdata volume.

### Native applications with PostgreSQL in Docker

Use Python 3.11 and Node 24 LTS or the locally tested Node 25.6.1. Start with the same .env. Stop the Compose applications first to free their ports.

~~~powershell
docker compose stop api web
docker compose up -d --wait db
py -3.11 -m venv .venv
Set-Location backend
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\python.exe initialize.py --demo
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1
~~~

In a second PowerShell window from the root run

~~~powershell
Set-Location frontend
npm.cmd ci
npm.cmd run build
npm.cmd run dev -- --host 127.0.0.1
~~~

### Configuration

See [.env.example](.env.example). POSTGRES_USER, POSTGRES_PASSWORD and POSTGRES_DB initialise a fresh volume only. Keep the local password for subsequent starts. POSTGRES_HOST and POSTGRES_PORT select the native connection. Compose overrides these internally with db and 5432. FRONTEND_ORIGINS is a JSON array of exact browser origins. VITE_API_URL is public browser configuration. Never put secrets in VITE variables. Ports bind to loopback. First builds require package and image downloads.

### HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Process liveness |
| GET | /health/db | SQL probe, returns 503 if unavailable |
| POST | /intelligence/runs | Process the fixed local exercise |
| GET | /intelligence/catalogue | Pinned Phase 3B records, aliases and retrieval metadata |
| GET | /intelligence/runs | Run history and decision references |
| GET | /intelligence/technologies | Latest inventory with product, offset and limit |
| GET | /intelligence/technologies/{tech_id} | Declaration, canonical identity and evidence |
| GET | /intelligence/vulnerabilities | Reviews by state and optional run_id, offset and limit |
| GET | /intelligence/vulnerabilities/{decision_id} | Decision, supporting observations and public metadata |
| GET | /intelligence/advisories/{identifier} | Cached CVE or verified alias |
| GET | /intelligence/status | Per-provider availability, timestamps, stale flags and sync errors |
| GET | /assets | Filter by discovered, attribution, tracked and shadow |
| POST | /inventory/runs | Process services-v1 synchronously |
| GET | /inventory/runs | Catalogue import counts and errors |
| GET | /inventory/websites | Website summary, optional environment |
| GET | /inventory/environments | Asset environment decisions |
| GET | /inventory/environments/{asset_id} | Rationale, conflicts, gaps and references |
| GET | /inventory/apis | Services, optional protocol |
| GET | /inventory/apis/{api_id} | API identity and base URL |
| GET | /inventory/apis/{api_id}/operations | Operations for one service |
| GET | /inventory/operations | Filter by protocol, environment and status, with sort, offset and limit |
| GET | /inventory/findings | Documentation review items and evidence |
| POST | /discovery/runs | Import violet-v1 synchronously |
| GET | /discovery/runs | Run history, newest first |
| GET | /discovery/runs/{run_id} | Outcome, evidence references and row errors |
| GET | /discovery/assets/{asset_id}/attribution | Explanation and supporting evidence IDs |
| GET | /evidence | Optional asset_id, limit (1–500) and offset |
| POST | /evidence | Import one fixed fixture by asset UUID, returning the original on repeat |
| GET | /scope/check | Evaluate organisation_id and asset_id without executing anything |
| GET | /docs, /redoc, /openapi.json | Interactive docs and schema |

~~~powershell
$api = 'http://127.0.0.1:8000'
$assets = Invoke-RestMethod "$api/assets?discovered=false"
$body = @{asset_id=$assets[0].id; fixture='bank-v1'; synthetic=$true} | ConvertTo-Json
Invoke-RestMethod "$api/evidence" -Method Post -ContentType application/json -Body $body
~~~

### Browser checks

With the seven original assets seeded, running Compose services, and Google Chrome installed, run these commands from the repository root. The tests import the demo twice and refresh the screenshots under docs/screenshots. The recovery test deliberately blocks one local request.

~~~powershell
Set-Location frontend
npm.cmd ci
npx.cmd playwright test --workers=1
~~~

### Boundaries

Local demo only. There is no user authentication, tenant isolation, production secret management or real-data ingestion. CORS controls browser access only. The database role needs schema creation rights for integration tests. Use a disposable development database. The assets API returns all rows. The UI loads evidence in batches and paginates locally. Refresh data manually. See [schema and decisions](docs/architecture.md).
