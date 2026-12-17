# Phase 4 · Local evidence review

## Windows setup

The verified machine used [Ollama for Windows](https://docs.ollama.com/windows) 0.40.23 from the [official standalone ZIP](https://github.com/ollama/ollama/releases/tag/v0.40.23). The downloaded SHA-256 matched the published digest `c43626a8ce01eb4c7b87cc2feca472871ce4acf040c8a3ddccde176e02af8358`. Extract the ZIP to D:\SurfaceTraceAI\bin or pass an alternate root to the helper. No model weights belong in the repository.

~~~powershell
.\scripts\start-local-ai.ps1
# Once the server is ready, install the models once from the public registry.
D:\SurfaceTraceAI\bin\ollama.exe pull qwen2.5:3b-instruct-q4_K_M
D:\SurfaceTraceAI\bin\ollama.exe pull all-minilm:22m
D:\SurfaceTraceAI\bin\ollama.exe list
docker compose up -d --build
Invoke-RestMethod http://127.0.0.1:8000/assistance/health
~~~

The helper uses a session-local model directory and launches a hidden server with cloud features disabled on 127.0.0.1 only. Start it again after reboot. Docker Desktop reaches that listener via host.docker.internal. If this route is unavailable, retain the offline engine and check Docker Desktop networking. Never bind the model service to a public interface. This is a single-user development setup without authentication. Only trusted local applications should share it.

| Local model | Installed size in bytes | Licence reported by Ollama |
| --- | ---: | --- |
| [Qwen2.5 Instruct 3.1B Q4_K_M](https://ollama.com/library/qwen2.5:3b-instruct-q4_K_M) | 1,929,912,432 | Qwen Research License, September 2024 |
| [all-MiniLM-L6-v2 via all-minilm:22m](https://ollama.com/library/all-minilm:22m) | 45,960,996 | Apache 2.0 |

The embedding model reports six BERT blocks, 384 dimensions, 22,565,376 parameters and F16 weights. The [report](../evaluation/ai-results.json) pins both installed digests. Check the Qwen terms before use beyond research. Model installation needs network access. Inference uses the installed files and cached public snapshot with no paid API, remote AI service or provider refresh.

## What the analyst sees

Use the existing seed, discovery, service and package exercises before opening the drawers. [Ownership](screenshots/ai-ownership.png), [environment](screenshots/ai-environment.png), [technology](screenshots/ai-technology.png) and [advisory](screenshots/ai-advisory.png) drawers offer an explicit explanation. The [search panel](screenshots/ai-search.png) returns three local source excerpts. A close semantic match can still be irrelevant. Check original observations before accepting advice.

GET /assistance/health checks installed tags, not a full inference. POST /assistance/search embeds plain terms locally. The in-memory index reads synthetic Evidence rows, 20 pinned public advisory summaries and four curated review policy excerpts. Text hashes, observation times, provenance and identifiers travel with results. No evaluation directory or truth file is mounted in the API.

POST /assistance/review accepts a record UUID, review kind and optional explain flag. It reads the engine result first. Clear cases skip generation unless explicitly requested. For ambiguous cases or explicit reviews, the service selects up to four linked observations, adds relevant public fix metadata for advisory review, ranks the context and retrieves one policy excerpt by normalized NumPy dot product. The model receives bounded text excerpts and no tools. Retrieved content cannot select endpoints, run commands or change authorisation.

Qwen selects an allowed classification or abstention, numbered evidence and an analyst action. The server validates structured output, requires the complete supplied observation set, maps numbers to source IDs and supplies the original rationale, gaps and conflicts. This is a constrained recommendation. The model cannot independently invent a fix, rewrite a version calculation, assert compromise or expand assessment scope. The [rejection example](screenshots/ai-rejected.png) shows an early live response that failed verification. Invalid output, missing evidence or an unavailable provider leaves the engine decision intact.

The provider defaults to one concurrent request, CPU inference, 2,048 context tokens, 96 generated tokens and a 90-second HTTP read timeout. Compose accepts AI_MODEL for an installed local model, AI_CONCURRENCY (1–2), AI_CONTEXT (1,024–4,096) and AI_TIMEOUT (5–180 seconds). The Windows helper serializes generation. The API caches 256 embedding batches by text and model digest and 128 inference responses by prompt, schema, context, model digests and source identities, hashes and timestamps. Restarting clears these caches. Token counts on a cache hit refer to the original generation.

## Reproduce the evaluation

From the repository root on Windows with the project virtual environment and Ollama running, use the following commands.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-evaluation.txt
.\.venv\Scripts\python.exe backend/evaluate_ai.py
docker compose exec -T api python -m pytest -q
docker compose exec -T api alembic check
Set-Location frontend
npm.cmd run build
$env:SURFACETRACE_LIVE_AI='1'
.\node_modules\.bin\playwright.cmd test tests/ai.spec.js --workers=1
~~~

The [ten case definitions](../evaluation/ai-cases.json) use one-based lines of [existing controlled observations](../datasets/synthetic/observations.jsonl). New combinations include masked declarations, conflicting parties and weaker associations. Individual records are reused. These cases do not constitute an independent real-world holdout. All methods see identical underlying records. The [manual labels](../datasets/ground_truth/ai.json) are opened for scoring only after predictions and cache trials finish.

A uses the existing attribution engine. B gives Qwen the ownership rubric and raw observations with no engine output. C runs A first and calls Qwen only for unknown cases. The plain and semantic variants differ by one retrieved policy excerpt. The verifier retains unknown when a proposed classification lacks both corroborating declarations. This design prevents model overrides and limits opportunities to improve on A. The benchmark measures ownership classification only. It does not score advisory candidate correlation or vulnerability applicability.

Confusion matrices use expected rows and predicted columns. Each class uses one-vs-rest counts and zero for undefined ratios. Macro-F1 averages all four classes, including unknown. Unknown counts as an abstention for coverage. Citation correctness is exact set agreement with the supplied registration and custodian lines, or the association lines if neither is present. Hybrid metrics use final verified citations. Unsupported rate counts wrong definitive labels or incomplete supporting sets among definitive decisions. It does not measure free-form prose. Invocation and coverage denominators are ten cases per method. Model inference caching is bypassed in the comparison. A separate repeated request measures caching. Times include local parsing, retrieval and verification where applicable. Memory is the largest post-case sum of Windows working sets for ollama.exe and llama-server.exe. It includes resident models even when a method does not invoke them and can miss transient peaks.

## Measured results on the i5-1235U

The 17 December 2026 run used CPU inference with both models already resident. Four cases were definitive (two owned, one third-party, one unrelated) and six were unknown. The full JSON contains per-class precision, recall, FP and FN, confusion matrices and per-case timings.

| Method | Macro-F1 | Coverage | Exact citations | Calls | Median over cases | Median invoked case |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Engine | 100% | 40% | 100% | 0/10 | 0.34 ms | N/A |
| Qwen alone | 18.75% | 0% | 80% | 10/10 | 4,481 ms | 4,481 ms |
| Hybrid without retrieval | 100% | 40% | 100% | 6/10 | 2,464 ms | 3,147 ms |
| Hybrid with retrieval | 100% | 40% | 100% | 6/10 | 3,186 ms | 3,443 ms |

Qwen alone predicted unknown throughout, missing p1, p2, p3 and p8. Its citations disagreed on p6 and p10. With zero definitive predictions its unsupported rate is undefined. The engine and hybrid methods had zero unsupported definitive results out of four. The semantic variant retrieved the ownership policy on six calls, but all six proposals failed output validation and fell back to the engine. Its final citation score therefore measures fallback behavior. The standalone benchmark includes policy among numbered records as a citation distractor. The console separates the policy from citable observations and constrains the citation count. This benchmark does not measure the complete drawer workflow.

No classification gain was observed. The highest sampled model working set was 2,344.2 MiB. Embedding batches recorded nine hits and three misses. A 173-input-token, 30-output-token request took 2,490.4 ms and its immediate cached replay took 0.03 ms. These are individual local measurements. Quantized Qwen remains optional for on-demand review because its latency and memory use fit this demonstration, while the deterministic path is substantially faster.

The final live Chrome workflow returned verified citations for all four drawers. Generation took 2,285 ms for ownership, 2,695 ms for environment, 2,119 ms for technology and 3,218 ms for advisory review. The two conflicting examples remained unknown or insufficient. These timings measure generation through the provider, excluding semantic ranking. The backend suite passed 48 tests. Alembic reported no pending changes.
