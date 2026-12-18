# Phase 9A verification audit

18 December 2026 · SurfaceTrace c095e71 · Review only

**The demo can produce findings before inventory exists.** An anonymous GET /assets returned 200 and an empty list. With no seeded assets, supply processing refused to run, yet downstream calculation returned 30 priorities. A populated dashboard therefore cannot establish that ingestion succeeded.

## 1. End-to-end integration and fresh installation — highest priority

1. **Priorities mix persisted and replayed inputs.** In backend/priorities.py:39–54, sources prefers the latest synthetic SupplyRun snapshot. A stubbed nonempty snapshot was returned intact. Missing or empty snapshots trigger build("demo") and absent public history triggers captured(). The empty database yielded 47 supply nodes. calculate always calls exercise("demo") for components, alongside database reads for sites, assets and evidence. The 30 results were calculated in memory. Persistence was not tested.
2. **Relationships reconstruct component applicability.** In backend/relationships.py:16–17 and 60 onward, project uses the shared supply and feed selection, then evaluates demo components against the selected feed. The projection contained 4 asset nodes, 9 components, 21 advisories and 30 decisions despite the empty asset list. Advisory data can come from saved history. Component relationships do not demonstrate a completed software import.
3. **Monitoring inherits both paths.** In backend/monitoring.py:63–124, observe reads database rows and adds demo components and shared source data. Runtime counts included 9 components, 35 dependencies and 30 applicability observations. The processing path also recalculates priorities. A change of input source could appear as monitored change. No scheduled job or alert delivery was exercised.
4. **Missing prerequisites have inconsistent outcomes.** In backend/catalog.py:103–136, missing host keys become per-record errors. POST /inventory/runs with services-v1 returned HTTP 200, processed 20 and added 0 with 0 duplicates. The status rule yields failed, and mixed success can yield partial. backend/catalog_api.py:95–104 commits the run. POST /supply/runs with supply-v1 returned HTTP 409 and “Seed the original demo first”. backend/supply_api.py:23–34 also checks the original payment dependency. Clients that check HTTP success alone can miss the catalogue failure.

**Acceptance test for future work.** Migrate an empty PostgreSQL database and check missing, partial and complete seed states. Require an actionable prerequisite response across modules and distinguish empty inventory from explicit replay. After ingestion, change a saved component version and dependency independently. Trace their run IDs, evidence and resulting changes through priorities, graph and monitoring. Repeat unchanged to check for duplicate events. Confirm that absent inputs cannot silently repopulate the live view.

## 2. Meaningful AI evaluation — high priority

5. **Review supports confirmation or abstention.** backend/assistance.py:137–172 supplied only unknown and abstain for an unknown decision. A controlled confirmation returned the exact engine explanation. Abstention uses fixed uncertainty text. The model can select an action and citations, but accepted reviews require every document. Reference coverage alone does not demonstrate reasoning quality.
6. **Hybrid predictions cannot improve classification by construction.** backend/evaluate_ai.py:30–57 invokes hybrid inference only on unknown cases. Only standalone mode assigns the proposed label. On observation 1, a controlled owned proposal with the expected citation produced these results.

   | Mode | Proposal | Scored prediction |
   |---|---|---|
   | Engine | None | unknown |
   | Alone | owned | owned |
   | Hybrid plain | owned | unknown |
   | Hybrid semantic | owned | unknown |

   Disagreement or citation mismatch also replaces returned references with expected references. Scored references can therefore hide model errors. This probe tests control flow and makes no claim that owned was correct.
7. **Generation sees incomplete evidence.** backend/local_ai.py:135 slices each record to 340 characters before JSON serialization. A marker starting at character 341 was absent from the captured prompt. Ranking uses up to 600 characters and the document hash covers the full text. An identifier can refer to evidence whose decisive detail was omitted.

**Acceptance test for future work.** Keep the deployed confirmation policy separate from an offline experimental classifier. Freeze held-out cases, retain raw proposals and citations before fallback, and score accepted changes against the engine on the same cases. Report corrections, regressions, abstention coverage, incorrect resolutions of genuinely unknown cases, citation accuracy and latency. Include matched cases with decisive evidence before and after the cutoff. Evaluate confirmation-only assistance on review quality and time saved. Version new evaluations separately.

## 3. Access and scale

8. **Application authentication is absent and pagination is partial.** backend/main.py:27–45 configures CORS. OpenAPI declared no security schemes. The asset read and both run requests reached handlers without credentials. External gateway controls were outside scope. Require authenticated reads and authorized mutations before shared deployment. Test anonymous and insufficiently privileged requests. In main.py:72–90, /assets loads all rows and filters in Python. Website and API lists also lack paging. Operations (catalog_api.py:186–193) and technology inventory (intelligence.py:236–240) accept server-side offsets and limits but slice materialized lists. Verify database-level filtering and stable ordering with a unique tie-breaker, bounded reads and complete traversal across pages.

## Verification limits

The repository virtual environment pointed to a missing interpreter. Checks used installed Python 3.11 with the environment’s packages, FastAPI TestClient and isolated in-memory SQLite tables from ORM metadata. Compatibility adjustments mapped JSONB to JSON, made the PostgreSQL advisory lock a no-op and restored UTC on refreshed inventory timestamps. SQLite initially dropped timezone information and failed response validation. The HTTP results above use the UTC adapter. Docker was unavailable. PostgreSQL migrations, concurrency, a seeded deployment and live model quality remain unverified. AI probes replaced provider responses and ranking and called prediction directly. No historical report was regenerated.
