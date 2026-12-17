# Phase 1 controlled discovery

## Operating boundary

The API accepts exactly {"fixture":"violet-v1"} at POST /discovery/runs. The server chooses datasets/synthetic/observations.jsonl and datasets/reference/approved.json. Both mounts are read-only. No URL, uploaded content, target, filename or external lookup is accepted. Keep the unauthenticated demo on loopback. Anyone with local API access can create run records. Only the fixed development catalogue is served. Held-out data stays outside the containers.

## Fixture contract

One UTF-8 JSON object per line, up to 4096 bytes each and 256000 bytes per observation file. Every row requires synthetic set to true, an offset-aware at timestamp (UTC year 2000–2100) and a source. These are fictional summaries, not native provider exports. The adapter registry in backend/observations.py maps source-specific fields to original JSON, UTC time and a unique set of subjects.

| Source | Extra fields | Subjects |
|---|---|---|
| dns, historical | name, rr, value | Name and answer. A requires IPv4, AAAA IPv6, CNAME, NS and MX a name |
| certificate | issuer equal to Demo CA, sans | 1–32 names or documentation addresses |
| network | subject, asn | Documentation address, AS64496–64511 |
| hosting | subject, service, shared | Identity with cloud, cdn or hosting metadata and a boolean |
| rdap | subject, registrant | Direct fictional registration declaration |
| inventory | subject, custodian | Direct fictional custodian declaration |

Only ASCII .example names and documentation addresses in 192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24 and 2001:db8::/32 are accepted. Names are lowercased and a final dot removed. Addresses are canonicalised. Extra fields and malformed records are rejected. The final demo row is deliberately incomplete.

## Persistence and review

Migration 844e0723811d adds discovery_run with status, timestamps, synthetic flag, input and insertion counts, duplicate count, JSONB processing errors and evidence UUIDs. Existing records and the assessment schema are unchanged. The synchronous importer commits a running record first, serialises imports using a transaction advisory lock, then commits the result. Invalid rows can produce a partial run. A fatal exception rolls back imported records and records failure. An interrupted process may leave a running record. Progress is indeterminate while the request is outstanding.

Each distinct subject of a row receives evidence. The unique source and provenance key uses the filename and SHA-256 of the normalised subject plus original key-sorted JSON. Whitespace and key order do not create extra evidence. Changed timestamps or content preserve history. Duplicate counts refer to asset–observation links. First and last seen use observation times from Phase 1 evidence. Evidence stores parsed JSON, not byte-for-byte source files.

Classification is calculated from all retained fixture observations at read time. Matching registration and custodian declarations for violet, partner or other yield owned, third-party or unrelated respectively. These are synthetic source roles, not externally verified attestations. Disagreement across history yields unknown with a conflict. Missing sources yield unknown with a gap. Repeated claims from one source, shared services, name similarity and certificates cannot independently establish ownership. Confidence categories are qualitative. No model is trained. No recorded owner, scope or assessment permission is created by attribution.

The independently maintained approved list is a JSON array of tracked identities. Imports refresh tracking for subjects encountered. An owned classification absent from the list is a possible shadow asset. Tracking does not establish ownership. Phase 0 records outside the import retain their original metadata. The current read model loads all fixture evidence and history in memory and is intended for small controlled datasets.

## Inspecting results

Use GET /discovery/runs and GET /discovery/runs/{run_id} for outcomes and errors. GET /assets?discovered=true accepts optional attribution (owned, third-party, unrelated, unknown), tracked and shadow booleans. GET /discovery/assets/{asset_id}/attribution returns supporting UUIDs and rationale. Match them against GET /evidence?asset_id={asset_id}. Original data and attribution are separate. See /docs for schemas.

## Reproduce the evaluation

Use the native Python environment from the README and a running local database. From the repository root run

~~~powershell
Set-Location backend
..\.venv\Scripts\python.exe evaluate.py
~~~

The runner processes evaluation/heldout.jsonl against evaluation/reference.json in a unique PostgreSQL schema, repeats the import and rolls back. Labels in datasets/ground_truth/heldout.json are hand-authored separately from the importer, loaded only after prediction, and encode intended class, distinct evidence link count and shadow flag. No independent human sign-off is claimed.

| Scenario | Label rationale |
|---|---|
| old.lotus.example | Owned archive absent from the approved list, with historical and repeated records |
| 203.0.113.9 | Shared address with no direct owner declaration |
| lookalike.lotus.example | Unrelated despite naming and certificate overlap |
| pay.cedar.example | Tracked third party |
| blank.lotus.example | Certificate only, unknown |
| mixed.lotus.example | Conflicting claims, unresolved |
| solo.lotus.example | Tracked organisational asset with only one exposed declaration |

Discovery compares exact normalised sets. Attribution uses one-vs-rest precision, recall and F1 for each of four classes, with equal weighting for macro averages. Evidence completeness is the sum of per-identity link counts capped at the expected counts divided by total expected links. It does not verify every field. Timing covers one initial import and decision read, excluding schema creation, replay, scoring and teardown.

### Recorded results

The [measured report](../evaluation/results.json) covers 16 rows, one rejected row and seven identities. Discovery found seven of seven with zero extra identities. Macro precision was 93.75%, recall 87.50% and F1 88.10%. The only error was solo.lotus.example classified as unknown, giving owned recall of 50%. All 19 expected links were counted. Two duplicate links were suppressed and replay added zero assets or evidence. No shadow flags disagreed. Initial processing took 140.47 ms on this run.

The sample is tiny, fictional and uses the same vocabulary as development. The results do not establish performance on external systems, banks or independently sourced observations. Timing varies by machine and database state.
