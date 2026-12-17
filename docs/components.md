# Phase 3B offline package comparison

After seeding the workspace, choose **Compare inventory** on either inventory page. The [nine fictional observations](../datasets/synthetic/components.jsonl) produce seven package matches with four advisory relationships each. The other two observations remain visible. The 28 decisions include four affected, 13 unaffected and 11 uncertain. **Run local review** restores the earlier exercise as the latest run. Replaying the same fixture reuses stored evidence and decisions.

[Inventory](screenshots/components.png) · [Reviews](screenshots/package-reviews.png) · [Conflicting releases](screenshots/package-conflict.png) · [Source details](screenshots/package-advisory.png) · [Mobile review](screenshots/expanded-vulnerabilities-drawer.png)

## Input contract

The API accepts a named exercise. The [parser](../backend/component_lab.py) checks the fixture hash and reads one synthetic observation per line. The original data, observation time and fictional host stay with the evidence. No arbitrary uploads, commands, dependency installation or embedded URL requests are supported. Tests block DNS and socket connections during replay of the in-memory comparison.

| Profile | Supported declaration |
| --- | --- |
| CycloneDX | JSON 1.5 with one library, matching name and Package URL, optional version |
| Python | One normalized requirement name with an optional exact == pin, without extras, markers or URLs |
| npm | One unscoped dependency with a version field |
| OS | Explicit Debian package and distribution, kept separate from upstream packages |
| Container | One declared package with Package URL and optional version |
| HTTP | Previously recorded synthetic metadata, retained without inferring an exact package |

## Public snapshot

The [pinned catalogue](../datasets/reference/catalogue-3b.json) contains 20 distinct CVEs with 20 GHSA aliases. Four records each cover Requests, Jinja2, Pillow, Lodash and Axios. The manual collection on 17 December 2026 UTC succeeded for all four providers. Minimist yielded no eligible selection. The sample takes up to four sorted CVE identifiers per package through CVE year 2024 from the first OSV response, filtering withdrawals, ambiguous aliases and unsupported range types. Coverage is historical and incomplete.

[OSV](https://google.github.io/osv.dev/post-v1-query/) supplies upstream ranges. [NVD](https://nvd.nist.gov/developers/vulnerabilities), [FIRST EPSS](https://api.first.org/epss/) and [CISA KEV](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) supplied context for all 20 records. Eleven have supported CVSS metrics. Missing values remain unknown. Source logs preserve retrieval times, status and response hashes. The application checks the snapshot digest and rejects duplicate identifiers.

From backend with the project virtual environment active, run `python catalogue_sync.py` only for an intentional public refresh. It sends fixed package references and public IDs independently of workspace data. It writes an ignored catalogue.local.json for separate review. The application and evaluation continue to use the pinned snapshot offline.

## Decisions and limits

A candidate is a relationship based on exact ecosystem and package identity. One supported OSV interval includes its introduction and excludes its fixed release. Numeric npm triples and ordinary PyPI releases are supported, including the OSV zero start sentinel. Prereleases, local builds, post releases, nonzero epochs, complex ranges, CPE configuration logic and distribution-specific patch ordering are outside the exercise.

An in-range release with unconfirmed deployment is potentially affected. Missing, conflicting or unsupported release evidence yields insufficient evidence. The conflict drawer shows both declarations. Otherwise membership determines affected or unaffected within the recorded interval. No authoritative supplier attestations are present. The exercise cannot determine backports, runtime conditions, compromise or the suitability of a particular upgrade. Review the linked upstream record and supplier guidance before drawing conclusions.

## Reproducing the comparison

Run `python evaluate_components.py` from backend in the project environment. Use the host checkout because the API container excludes the [evaluation observations](../evaluation/components.jsonl) and [manual labels](../datasets/ground_truth/components.json). Labels use ascending CVE identifier order per package. Both methods parse the same observations and see the same snapshot before the evaluator reads labels. A treats a case-insensitive package name substring as affected. B uses the identity and interval rules above.

Twenty components × 20 advisories give 400 possible pairs. Fifteen components contribute four reviewable pairs each. Five controls contribute none. Of the 60 reference candidates, 15 are affected, 32 unaffected, five potentially affected and eight insufficient. The remaining 340 pairs are noncandidates.

| Measure | A · Name | B · Evidence |
| --- | ---: | ---: |
| Candidate precision / recall | 78.95% / 100% | 100% / 100% |
| Candidate false positives / negatives | 16 / 0 | 0 / 0 |
| Affected precision / recall | 19.74% / 100% | 100% / 100% |
| Affected false positives / negatives | 61 / 0 | 0 / 0 |
| Four-class macro-F1 | 10% | 100% |
| Abstention rate | 0% | 21.67% |
| Definitive coverage | 100% | 78.33% |
| Accuracy among definitive decisions | 25% | 100% |
| Evidence completeness | 100% | 100% |
| Median time over 25 runs | 0.7352 ms | 1.0515 ms |

Candidate and binary affected metrics use all 400 pairs. Only affected is positive. Macro-F1 averages four class scores on the 60 reference candidates, requiring exact agreement even for uncertainty. Both uncertain outcomes and any missed candidate count as abstentions for coverage. Definitive accuracy uses only affected or unaffected predictions on reference candidates. B made 47 definitive calls. Completeness checks for a timestamp, original data and a reason, without scoring their quality. Timing includes reading and validating local data and computing decisions, excluding scoring, database operations and networking.

The [full report](../evaluation/components-results.json) lists all 61 baseline errors, including 16 extra candidates and 45 incorrect states on true candidates. B had no disagreements. These are correlated cases from a small designed fixture with manually authored labels. Independent validation and real-world performance remain unestablished.
