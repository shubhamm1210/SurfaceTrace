# Phase 9C · Offline AI reliability and evaluation

Base commit 36fa76d76f7a9188120de1c19af171be37394f19. The [Phase 9A audit](phase-9a-audit.md) and [Phase 9B integration report](../evaluation/phase9b-integration.md) establish the starting point. The [new results](../evaluation/phase9c/README.md) include measured model responses and comparison methods. Historical reports remain unchanged.

## Findings from the previous implementation

**Confirmed from source and historical results**

- The [old evaluation](../evaluation/ai-results.json) recorded unknown on all ten standalone ownership calls. Unknown was a valid class. The benchmark counted it as abstention. Six cases actually required unknown, so always answering unknown yielded six correct predictions and macro-F1 0.1875. The deterministic engine already classified all ten correctly.
- The old semantic hybrid appended policy as a numbered record and prohibited citing it. The benchmark discarded validation errors and replaced invalid citations with expected ones. During a pre-edit replay on the same model digests, all six calls cited the policy guide. See the [replay observations](../evaluation/phase9c/legacy-replay-v1.json).
- The hybrid invoked the model only on unknown cases and assigned its proposed label only in standalone mode. Neither hybrid could change a prediction. The product prompt also exposed the engine result and allowed only that label or abstention.
- Generation sliced each document to 340 characters and ranking sliced each to 600. These were fixed limits without tokenizer accounting. A reference could identify a record whose decisive field never reached the model. The original choice of these constants is undocumented.

**Hypotheses and limits**

The conservative two-declaration rule, compact model, ambiguous associations and overrepresentation of unknown cases may contribute to Qwen's abstention pattern. No controlled ablation isolated those causes. The replay identifies a reproducible validation failure. It cannot prove what the historical model emitted because the old report did not keep raw rejected outputs.

## How assistance works

The application is a single fictional workspace. It accepts a fixed review kind and UUID or a short search query. Server-side queries require synthetic evidence and assets under the violet.example namespace. Named ownership must belong to Synthetic Violet Bank. Unassigned hosts in that namespace remain visible to support reconciliation. Other organisations cannot be selected by the requester. Public advisory metadata comes from approved stored records. Dependency paths describe known links without granting access to another owner's inventory. This is a scope filter for the controlled dataset, not authentication or a general multi-tenant security boundary.

- **Search** compares inverse-frequency lexical matches or MiniLM vectors. Auto mode falls back to lexical search when semantic inference fails. Exact duplicates share a representative source and hash. Source IDs, provenance, timestamps and original text remain available. A weak match can return an empty result. A similarity score does not assert factual support.
- **Reconciliation** displays recorded ownership and environment explanations, gaps and conflicts even when inference fails. The model receives the evidence and allowed vocabulary without the engine label. A proposal may disagree. The UI identifies the difference and calls for human review.
- **Findings and impact** use bounded, extractive summaries. The model can select a contribution or a documented path. The server verifies the selected key against the cited record and renders the corresponding persisted value. Missing values stay unknown. Applicability uses package and advisory evidence. Dependency paths are displayed separately because reachability cannot establish version applicability.
- **Validation** permits only typed classifications, numeric citation references and predefined review actions. It rejects extra fields, unknown actions, duplicate or out-of-range citations and omitted mandatory evidence. Abstention is explicit. Review packets require all decision evidence. Experimental benchmark calls may cite a subset, scored against the worksheet. No free-form generated factual claim is rendered. Citation checks establish identity, not truth.
- **Authority** remains with the existing engine and analyst workflow. The inference code exposes no tools, writes, scan targets or authorization operations. Evidence is untrusted data. Prompt injection cannot select an arbitrary operation, though it can still influence an allowed proposal. Read-only recommendations must be independently checked.

## Local resource limits

The existing Ollama service reported 0.40.23. Direct and ordinary loopback requests succeeded. The provider ignores proxy environment settings. No proxy variables were observed in the execution shell. Model metadata showed both models resident with zero VRAM, Qwen at 2048 tokens and MiniLM at 256. The provider requests CPU operation, bounds concurrency to one by default, permits at most two concurrent calls and allows one connection retry. Request timeout defaults to 90 seconds and is configurable from 5 to 180 seconds. A busy slot can temporarily make health checks report unavailable.

The generation budget counts serialized UTF-8 bytes conservatively, with 192 positions reserved for the chat template and output, including up to 96 generated tokens. AI_CONTEXT is clamped to 1024–2048. Up to eight complete records are selected. Incomplete mandatory packets fail closed. This can skip otherwise usable long evidence. MiniLM uses ordered, lossless word-aware passages up to 192 bytes, configurable with AI_EMBED_BYTES from 32 to 192, with provider truncation disabled. These are conservative estimates rather than tokenizer measurements. A live 694-byte input was reassembled exactly from passages of 190, 190, 190 and 124 bytes. All four embeddings had 384 dimensions.

Embedding batches and model completions use bounded in-process LRU caches. Keys include input text or prompt, model digest, evidence identity, source, time, content hash and response schema as applicable. Restarting the application clears caches. Provider methods for versions, embeddings and generation remain separate from application logic. No cloud dependency is needed.

## Independent PowerShell verification

From the repository root in Windows PowerShell with Python 3.11, the existing virtual environment packages and the existing local Ollama service available, run the following commands. They do not pull models, restart Ollama or connect to the development database.

~~~powershell
curl.exe --noproxy "*" -fsS http://127.0.0.1:11434/api/version
curl.exe --noproxy "*" -fsS http://127.0.0.1:11434/api/tags
.\scripts\evaluate-phase9c.ps1
curl.exe --noproxy "*" -fsS http://127.0.0.1:11434/api/ps
~~~

For a deterministic and lexical run without model calls, use the following command.

~~~powershell
.\scripts\evaluate-phase9c.ps1 -BaselineOnly
~~~

Each invocation creates a new ignored directory under .local and prints its location. The runner sets process-only limits and restores previous values. Raw evaluation JSON is restricted to the closed vocabulary and integer references. Unexpected fields are replaced by a redaction marker. Hashes distinguish original responses. The public API never returns raw completions. The [worksheet](../evaluation/phase9c/worksheet.csv) uses one-based record positions in [cases.jsonl](../evaluation/phase9c/cases.jsonl). The runner reads truth only after inference. Do not use the historical evaluate_ai.py writer for this evaluation.

## Regression procedure

Use a separate empty PostgreSQL database with backend settings explicitly pointed at it. Never run initialization or browser state transitions against a deployment you want to preserve. See the [setup guide](../README.md). With the backend environment activated, run these from the backend directory.

~~~powershell
python -m alembic upgrade head
python -m alembic current
python -m alembic heads
python -m alembic check
python -m pytest -q
python initialize.py --demo
~~~

Run the API and frontend on the test workspace after pytest completes. The monitoring tests use database-wide advisory locks. Running both suites concurrently can return a busy response. Use a disposable checkout for browser tests because the existing specs save screenshots. From the frontend directory run the following.

~~~powershell
npm.cmd run build
$env:SURFACETRACE_LIVE_AI = '1'
npx.cmd playwright test --workers=1
Remove-Item Env:SURFACETRACE_LIVE_AI
~~~

The regression suite uses provider doubles to exercise malformed output, citations, instruction injection, disagreement, explicit abstention, unavailable models, cache invalidation and isolation. The versioned evaluation and live browser workflows use actual Ollama. The user's independent PostgreSQL 16.16 verification applies to Phase 9B. Phase 9C verification used isolated PostgreSQL 17.12 with no changes to existing Compose volumes. Browser verification on the user's Compose deployment remains separate.
