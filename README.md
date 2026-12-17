# SurfaceTrace · Phase 0

AI-BUGS · Shubham Kumar (team leader) and Kundan Saw · AUreka 2026

A local inventory and evidence foundation for a future external attack surface intelligence platform. React and Vite call a FastAPI application backed by PostgreSQL 16, SQLAlchemy 2 and Alembic. No discovery, active assessment, inference, cloud accounts or paid services are involved.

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
docker compose exec -T api python seed.py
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
..\.venv\Scripts\python.exe seed.py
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
| GET | /assets | Inventory with optional owner |
| GET | /evidence | Optional asset_id, limit (1–500) and offset |
| POST | /evidence | Import one fixed fixture by asset UUID, returning the original on repeat |
| GET | /scope/check | Evaluate organisation_id and asset_id without executing anything |
| GET | /docs, /redoc, /openapi.json | Interactive docs and schema |

~~~powershell
$api = 'http://127.0.0.1:8000'
$assets = Invoke-RestMethod "$api/assets"
$body = @{asset_id=$assets[0].id; fixture='bank-v1'; synthetic=$true} | ConvertTo-Json
Invoke-RestMethod "$api/evidence" -Method Post -ContentType application/json -Body $body
~~~

### Browser checks

With the seven seeded assets, running Compose services, and Google Chrome installed, run these commands from the repository root. The tests refresh the screenshots under docs/screenshots. The recovery test deliberately blocks one local request.

~~~powershell
Set-Location frontend
npm.cmd ci
npx.cmd playwright test
~~~

### Boundaries

Local demo only. There is no user authentication, tenant isolation, production secret management or real-data ingestion. CORS controls browser access only. The database role needs schema creation rights for integration tests. Use a disposable development database. The assets API returns all rows. The UI loads evidence in batches and paginates locally. Refresh data manually. See [schema and decisions](docs/architecture.md).
