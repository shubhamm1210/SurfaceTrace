# Phase 9C analyst console and verification

Windows 11, 18 December 2026. The [AI design](phase9c-ai-reliability.md) and [evaluation tables](../evaluation/phase9c/README.md) cover the model boundary, failure modes, data splits, denominators and limitations. The saved held-out files were left unchanged. The console uses the existing React JavaScript stack, local Inter, Lucide and Cytoscape.

## Analyst workflows

| Area | Changes and examples |
| --- | --- |
| Overview | [Before](screenshots/phase9c/before-1366-overview.png) and [after](screenshots/phase9c/after-1366-overview.png). Pending and urgent counts open filtered queues. The timeline summary excludes controlled replay. Distributions and evidence come from persisted inventory. |
| Asset inventory, infrastructure and discovery | Ownership, tracking and assessment permission remain separate. Review indicators, evidence drawers and partial run errors retain the rejected line and outcome. |
| Website inventory | [Before](screenshots/phase9c/before-1366-websites.png), [after](screenshots/phase9c/after-1366-websites.png), [tablet](screenshots/phase9c/tablet-websites.png), [phone](screenshots/phase9c/after-390-websites.png). Host, service, documentation, exposure, products, last observation and review action share a row. The [drawer](screenshots/phase9c/after-1366-websites-detail.png) links to related records. |
| APIs, technology and vulnerabilities | Operation versions, protocol and declared authentication support source comparison. [Technology details](screenshots/phase9c/after-1366-technologies-detail.png) and [advisory review](screenshots/phase9c/ai-advisory.png) distinguish observed versions, conflict, applicability and severity. |
| Providers and graph | Shared service filtering, impact paths and [graph inspection](screenshots/phase9c/after-1366-graph.png) with reset, fit and a relationship key. Paths describe recorded dependencies. Deployment still needs verification. |
| Threats and monitoring | Shared navigation, table and drawer styles apply to the existing public snapshot, changes and alerts. Monitoring shows run mode, freshness warnings and replay origin. |
| Prioritisation | [Before](screenshots/phase9c/before-1366-priorities.png) and [after](screenshots/phase9c/after-1366-priorities.png). Band filters, host context, score contributions, ranges, workflow and history are available from the queue. |
| Evidence and assistance | [Copyable observation](screenshots/phase9c/after-1366-evidence-detail.png), [scoped search](screenshots/phase9c/ai-search.png), [checked references](screenshots/phase9c/ai-environment.png) and [abstention](screenshots/phase9c/ai-technology.png). Review retains the saved decision and exposes supporting records. |

## Verification record

- Isolated PostgreSQL 17.12 on loopback 55439. Backend checks used phase9c_checks_1812 and Chrome used phase9c_ai. The two databases isolate monitoring advisory locks. Alembic upgraded a fresh database to b8af015e5182 and detected no new operations. Two explicit demo initializations each returned 34 findings and 304 monitored records with snapshot hash 85a1db5b34e52dd4784b606539b6198a0d6653b232ba84ab637b38a1fe5bae54. The second emitted zero events after 54 on the first and skipped recalculation. Both rejected the intentionally incomplete discovery line 23. The API restart retained the browser workspace.
- Backend suite passed 77/77 in 43.20 s with a Starlette TestClient deprecation warning. Final Playwright run passed 15/15 in 1.4 minutes with Chrome, one worker and SURFACETRACE_LIVE_AI=1. Test copies redirected ports 5173 and 8000 to 55173 and 58009 and screenshots to an ignored directory. Only selected captures were copied here. API failure and unavailable review used controlled request interruption.
- Genuine Ollama 0.40.23 calls used Qwen at 2048 tokens and MiniLM at 256 with zero reported VRAM. A 13,545-byte Unicode record reconstructed exactly across 71 non-overlapping passages of at most 192 bytes. MiniLM returned 71 vectors of dimension 384 with truncation disabled. Byte limits are conservative approximations. No exact tokenizer was added. In the final workflow the priority summary cited the saved 20-point exposure contribution. An earlier live attempt was rejected. Technology abstained. The examples do not measure accuracy.
- Captured all 14 routes at 1366×768, 1440×900, 1280×720, 1920×1080, 1024×768 and 390×844. The completed 84-view sweep logged no page overflow or browser errors. Corrections included a structured observation rendering failure, missing mobile exposure, last-run text wrapping and a 50px internal website table overflow. Targeted checks after corrections showed zero overflow with either sidebar state at 1024. Inspected loading, failure and retry separately. This is a Chrome visual review, without formal WCAG certification.
- Vite entry JS changed from 817.70 kB (256.23 gzip) to 281.54 kB (90.45 gzip). Route chunks load on demand. Cytoscape accounts for 431.47 kB (136.29 gzip) when needed. All emitted JS together totals 831.91 kB (266.29 gzip summed separately). CSS grew from 14.33 to 25.62 kB. The benefit is deferred transfer. No load-time benchmark was run. The build retained dependency directive warnings.

## Interactive Windows verification

The sandbox could not resolve the docker executable. Docker Desktop owned the forwarded ports. The existing 8000 API connected to its database but lacked the new search mode in OpenAPI. Its image and Compose project could not be identified from HTTP. Leave the original projects in place.

From the repository root with the existing local .env and Docker Desktop running, use Windows PowerShell. The first command inventories projects and volumes. The second creates a unique project with its own volume and rebuilds from the checkout. It leaves the preview running and prints a stop command. It requires free ports 55490, 58090 and 55190 and access to build dependencies.

~~~powershell
.\scripts\verify-phase9c.ps1
.\scripts\verify-phase9c.ps1 -BuildIsolated
Invoke-RestMethod http://127.0.0.1:58090/assistance/health
Start-Process http://127.0.0.1:55190
~~~

Confirm PostgreSQL 16, migration state, repeat initialization and model availability. Open Vulnerabilities, search local evidence and request an advisory review to verify inference through Docker Desktop. These Compose checks are pending. The script was syntax checked only. To repeat offline evaluations independently use the [PowerShell evaluation runner](../scripts/evaluate-phase9c.ps1), which creates a fresh ignored output directory.

Authentication, server-side inventory pagination, prospective external evaluation and larger organisation-scale retrieval testing remain open. The website technology join requests up to 500 records. Some narrow views intentionally place secondary details inside drawers. The synthetic workspace is intended for local review only.
