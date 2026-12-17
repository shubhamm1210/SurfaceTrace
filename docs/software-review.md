# Offline software and advisory review

This is a bounded exercise about one public advisory on fictional assets. It supports case review, not arbitrary target fingerprinting, general vulnerability discovery or certification of patches. No record describes AU Bank. No assessment authorisation is granted.

## Reproduction

From the repository root, complete the README's Compose setup and seed. The checked-in snapshot is sufficient for offline review after dependencies and images have been installed. The review API accepts only the named exercise. It checks the LF-normalised fixture hash before importing the [approved observations](../datasets/synthetic/technology.jsonl).

~~~powershell
docker compose up -d --build
docker compose exec -T api alembic current
docker compose exec -T api alembic check
docker compose exec -T api python seed.py
Invoke-RestMethod http://127.0.0.1:8000/intelligence/runs -Method Post -ContentType application/json -Body '{"fixture":"software-lab-v1"}'
docker compose exec -T api python -m pytest -q
docker compose exec -T web npm run build
Set-Location frontend
npm.cmd ci
npx.cmd playwright test --workers=1
Set-Location ../backend
..\.venv\Scripts\python.exe evaluate_software.py
~~~

The last command uses the README's native virtual environment. It reads the pinned reference snapshot even after a refresh. Timing is measured again and may differ. No credentials are required.

### Optional public refresh

From backend, run the following manually with the native environment.

~~~powershell
..\.venv\Scripts\python.exe public_advisories.py
~~~

The utility issues fixed HTTPS GET requests only. It has no application database dependency, sends no asset or organisation data, ignores environment proxies and follows no redirects. It does not use an NVD key. Request timeouts are 6 seconds for connecting and 12 seconds for other I/O. Each provider response is bounded at 5,000,000 decoded bytes. A transport or HTTP error allows at most one retry. Within one sync, request spacing is seven seconds for the shared NVD host and one, two and three seconds respectively for OSV, FIRST and CISA. Run only one sync at a time.

The utility validates and extracts a narrow subset, records raw response SHA-256, normalised checksum and retrieval time, and replaces the ignored public-advisories.local.json atomically. A failed source retains its previous cached record when available and reports the error type. The API uses that local overlay if present. The mounted directory is read-only inside the API container. Re-run the local review to attach a fresh snapshot. Source timestamps older than seven days are marked stale. This is a local freshness convention. Decisions remain tied to their historical snapshot. A checksum detects accidental changes and does not authenticate the publisher.

## Public metadata

The [pinned snapshot](../datasets/reference/public-advisories.json) retains selected facts, not full provider responses or advisory prose. One CVE and its verified alias form one advisory. All timestamps below are UTC on 17 December 2026.

| Provider | Retrieved | Extracted facts |
|---|---|---|
| [NVD CVE API](https://nvd.nist.gov/developers/vulnerabilities) | 10:22:02 | [CVE-2024-35195](https://nvd.nist.gov/vuln/detail/CVE-2024-35195), deferred, no configuration tree, CVSS 3.1 score 5.6 from GitHub's secondary metric |
| [OSV API](https://google.github.io/osv.dev/api/) | 10:22:03 | [GHSA-9wx4-h78v-vm56](https://osv.dev/vulnerability/GHSA-9wx4-h78v-vm56), PyPI package, release events and [supplier reference](https://github.com/psf/requests/security/advisories/GHSA-9wx4-h78v-vm56) |
| [FIRST EPSS](https://www.first.org/epss/data) | 10:22:04 | 16 December score 0.0034 and percentile 0.29183 |
| [CISA KEV](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | 10:22:05 | Absent from that catalogue dated 16 December |
| [NVD CPE API](https://nvd.nist.gov/developers/products) | 10:22:30 | Two historical CPE examples from the first results page. Both are deprecated and excluded from identity decisions |

This product uses data from the NVD API but is not endorsed or certified by the NVD. OSV metadata credits the GitHub Advisory Database and Python Requests maintainers. EPSS is published by FIRST. CVSS measures severity, EPSS estimates exploitation likelihood over the next 30 days and KEV describes documented exploitation in the wild. Neither positive nor negative catalogue membership establishes compromise or safety of an asset. The console keeps missing values unknown. No combined score is computed.

## Data model and decisions

Alembic d18ae87ca236 follows a2291af19660. Product stores registry identity, Technology links one declaration to original Evidence, Advisory holds a public identifier and verified aliases, AdvisorySnapshot stores the public source metadata, Applicability references the snapshot, advisory, technology and unverified Finding, and IntelligenceRun retains the IDs and processing errors for each replay. Public records have synthetic false. Exercise observations and results have synthetic true. Decision hashes include the snapshot, supporting observation IDs and explanation. Equivalent replays reuse previous evidence and decisions. New run history is retained. See the README endpoint table and /docs.

The nine fictional input forms have source-specific declaration fields for server, framework, application, dependency, package, distribution, runtime, database engine and cloud service. These are explicit labels, not raw HTTP, infrastructure or container parsers. The small registry in software_review.py maps exact labels to canonical names and package URLs where available. Similar names do not inherit identity. A declared version means an inventory supplied it, not independent verification. Missing labels and versions remain unknown. The two deprecated CPE examples do not justify an active CPE mapping.

An exercise author preassigns a review by CVE or alias. The gate checks the supported identity and verified alias before review. Multiple declarations for the same asset and product are retained. The one supported package exercise uses packaging.version for PEP 440 release ordering and a single OSV ecosystem range with an initial introduction and exclusive fix. Missing prerequisite attestations yield Potentially affected only when the release condition is supported. An explicit synthetic exclusion or fixed release yields Unaffected. Affected means supported exercise conditions, never exploit success.

Conflicts, unsupported ranges, missing versions, withdrawn or rejected records, distribution revisions, complex NVD configurations and unsupported release forms require manual review. No CPE expression evaluator, distribution-specific comparator or authoritative backport feed is implemented. The fictional supplier statements test disagreement only and cannot verify real backports. No live scanning, searching for applicable CVEs, testing configurations, exploit downloads or automatic link navigation occurs.

## Held-out evaluation

The [exercise cases](../evaluation/software.jsonl) are separate from development records. The runner opens [hand-authored labels](../datasets/ground_truth/software.json) after prediction. They have not been independently adjudicated. The [report](../evaluation/software-results.json) covers 23 rows, 21 cases, 20 identified products by case, 14 verifiable versions and 13 assigned advisory cases. Identity precision and recall, mapping accuracy, verifiable version accuracy and evidence completeness each measured 100%. Completeness checks the existence of source, time, declaration, reasoning and matched metadata, not correctness of every field.

A predicts Affected on a product substring. B uses explicit case assignments plus the conservative declaration review. Both consume the same rows, but B has assignment metadata which the naive comparator ignores. Candidate recall here measures coverage of preassigned cases, not discovery of unseen CVEs. The four-class comparison covers 13 assigned cases. The binary calculation covers all 21, with only Affected counted as positive. Any uncertain prediction on a truly affected case is a false negative. Potentially affected and Insufficient evidence remain distinct classes and are never removed from scoring. An uncertain prediction counts as correct in four-class scoring only if that is the intended label.

| Metric | A | B |
|---|---:|---:|
| Candidate recall | 100% | 100% |
| Affected precision, all cases | 21.43% | 100% |
| Affected recall | 100% | 100% |
| Four-class macro-F1 | 9.38% | 100% |
| False positives / 18 | 11 (61.11%) | 0 |
| False negatives / 3 | 0 | 0 |
| Uncertain decisions | 0 | 7 |
| Local processing | 0.106 ms | 0.586 ms |

| Class | Support | A precision / recall / F1 | B precision / recall / F1 |
|---|---:|---|---|
| Affected | 3 | 23.08% / 100% / 37.50% | 100% / 100% / 100% |
| Unaffected | 3 | 0% / 0% / 0% | 100% / 100% / 100% |
| Potentially affected | 1 | 0% / 0% / 0% | 100% / 100% / 100% |
| Insufficient evidence | 6 | 0% / 0% / 0% | 100% / 100% / 100% |

B issued six definitive decisions out of thirteen. Correctly preserving seven uncertain labels explains the perfect four-class score. The benchmark is a small consistency test with one public advisory, invented prerequisites, explicit product labels, no real patch verification and no independently sourced traffic. Timing excludes network, persistence and scoring. These results cannot establish performance on real banking systems.
