# Phase 9B integration verification

18 December 2026 · Windows x64 · Python 3.11 · PostgreSQL 17.12

The empty database returned zero dashboard counts and an empty graph. The explicit offline demonstration produced 34 priorities. Running the demonstration again preserved the same 34 priority revisions and created zero additional monitoring events.

## Environment and scope

The baseline was c095e71 and the [Phase 9A audit](../docs/phase-9a-audit.md). A password-protected PostgreSQL cluster used a separate data directory and loopback port 55439. A fresh database named phase9b_final was migrated from empty to b8af015e5182. Alembic current and heads agreed and alembic check reported no new operations. No migration was required.

The Windows shell could not resolve docker. **Verification on the user's local Docker Compose stack and PostgreSQL 16 remains pending.** No existing Docker volumes were used. PostgreSQL 17 results cover a different deployment. Python used the installed 3.11 interpreter with packages from the repository virtual environment because the original interpreter path was missing.

## Measured database results

Measurements used separate SQLAlchemy sessions before and after two calls to the demonstration workflow, before browser interactions. Counts cover saved rows except for the projected graph, dashboard and monitoring snapshot. Run logs intentionally record repeat attempts.

| Measure | Empty | First run | Repeat |
|---|---:|---:|---:|
| Assets | 0 | 16 | 16 |
| Evidence | 0 | 64 | 64 |
| Technologies | 0 | 9 | 9 |
| Baseline applicability decisions | 0 | 28 | 28 |
| Websites / API operations | 0 / 0 | 6 / 10 | 6 / 10 |
| Registered dependencies / supply snapshots | 0 / 0 | 1 / 1 | 1 / 1 |
| Providers / public advisories | 0 / 0 | 9 / 21 | 9 / 21 |
| Advisory snapshots | 0 | 3 | 3 |
| Priorities / total revisions | 0 / 0 | 34 / 34 | 34 / 34 |
| Open reviews | 0 | 20 | 20 |
| Graph nodes / edges / paths | 0 / 0 / 0 | 173 / 202 / 20 | 173 / 202 / 20 |
| Monitoring observations / cumulative monitor events | 0 / 0 | 304 / 54 | 304 / 54 |
| Assessment grants | 0 | 0 | 0 |

The first monitoring cycle recalculated priorities. The second skipped recalculation and returned the same snapshot hash. The 54 initial monitor events reflect evidence age on the test date. The dashboard also includes a separately persisted public alert. Discovery reported its documented partial result on both imports because line 23 lacks a value. Only that specific partial result with saved evidence is accepted.

## Scenario checks

| Scenario | Observed result |
|---|---|
| Empty | No graph nodes or paths. Missing processing prerequisites returned HTTP 409 and guidance. No manual monitoring run was created. |
| Seed only | Monitoring and supply processing were blocked until upstream imports. |
| Partial | Component import exposed nine component nodes without inventing providers or current advisory decisions. Priority calculation remained blocked. |
| Completed and repeated | Counts above stayed stable. Review history remained intact. Active assessment remained unauthorized. |
| Failure and recovery | An injected discovery failure blocked monitoring and priorities despite prior success. Reprocessing restored readiness. Removing the saved dependency invalidated the supply projection and removed risk paths. |
| Application restart | On the first isolated database, stopping and starting Uvicorn preserved identical sorted IDs for 34 priorities, 173 nodes, 202 edges and three monitoring runs. The database remained running. |
| Traceability | A scored priority resolved to original component evidence, technology, baseline decision and public snapshot. Graph edges matched the evidence UUID and priority revision hash. Downstream processing succeeded with fixture readers patched to fail. |
| Changed input | Changing a stored website exposure triggered recalculation, changed the score or interval and preserved the prior evidence. The next unchanged cycle skipped recalculation. |

## Regression verification

- Python regression and integration suite passed 64 tests in 33.66 seconds using isolated schemas. Starlette emitted one TestClient deprecation warning.
- The Vite production build passed with bundle-size and module-directive warnings.
- Chrome Playwright passed all 11 workflows. Copies of the specs used ports 55173 and 58009 and redirected screenshots to ignored storage. The console test now checks the implemented supply action in place of its obsolete Phase 3 placeholder. The AI workflow used its offline path.
- Provider sync, live models, real organizations and active assessments were outside this run. Historical evaluation reports were left intact.

## Reproduction

Point the backend settings at a new PostgreSQL database. Follow the [initialization instructions](../README.md), repeat the demonstration, and run the commands below from the backend directory.

~~~powershell
python -m alembic current
python -m alembic heads
python -m alembic check
python -m pytest -q
~~~

The integration tests create isolated schemas and roll back their transactions. For browser verification, use a disposable initialized workspace. The browser workflows update local review states and write screenshots by default.
