# Phase 5 · Third-party review

[Providers](screenshots/supply-providers.png) · [Evidence](screenshots/supply-provider.png) · [Graph](screenshots/supply-graph.png) · [Impact](screenshots/supply-impact.png) · [Mobile](screenshots/supply-mobile.png)

After Compose startup and seeding, POST /supply/runs accepts only `{"fixture":"supply-v1"}`. GET /supply/runs lists distinct snapshots. GET /supply/graph returns the latest snapshot. Its projections are /supply/providers, /supply/providers/{key}, /supply/components, /supply/dependencies?root=checkout&depth=6 and /supply/impacts. A replay reuses the same run ID. No imported text is evaluated or fetched.

The [demo](../datasets/synthetic/supply.json) uses nine fictional providers and four business services. The CycloneDX 1.5 dependency section and package adjacency lists reference the [Phase 3B declarations](../datasets/synthetic/components.jsonl) by local component ID. These are fictional relationships, including the links between packages. The catalogue identifiers and recorded upstream ranges are genuine. No arbitrary SBOM import, runtime assessment or automatic supplier verification is provided.

The graph contains one organisation, four services, four assets, nine providers, eight components, one unresolved reference and twenty advisories. Of 63 edges, four connect the organisation to services, 31 represent dependencies and 28 preserve package applicability decisions. Identical declarations collapse. Distinct conflicting observations remain visible. Contract and inventory declarations are confirmed within the exercise, associations are inferred, and disputed, missing or unresolved links remain unknown. Provider verification reflects the least certain incoming link. Concentration counts distinct reachable services, including uncertain links. Four providers serve multiple services in the demo.

Traversal follows outgoing dependencies up to six hops. NetworkX prefers a fully confirmed shortest path within that bound, otherwise it keeps one shortest available route with uncertainty. Cycles cannot repeat a node within a selected route. Depth excludes the terminal advisory edge. Alternative routes remain inspectable in the graph. Affected upstream versions on confirmed routes indicate potential impact only. Unconfirmed routes, conflicting releases and uncertain applicability go to review. Unaffected decisions stay on the graph. No path proves runtime exposure, compromise, ownership or assessment permission. Optional Phase 4 explanations require a matching active package review and cannot change the path or applicability.

## Evaluation

Run `python backend/evaluate_supply.py` from the project root in the host virtual environment. [Development](../datasets/synthetic/supply.json) and [evaluation](../evaluation/supply-held.json) graphs are processed before loading [manual labels](../datasets/ground_truth/supply.json). The second scenario varies an earlier development draft, with expected outcomes recorded before executing the final variant. Both use the same catalogue and component inventory. This is a small synthetic regression check with no independent external validation.

| Measure | Development | Held variant |
| --- | ---: | ---: |
| Unique dependency pairs | 31 | 19 |
| Extraction precision / recall | 100% / 100% | 100% / 100% |
| Classification accuracy | 31/31 | 19/19 |
| Potential service, component and advisory triples | 8 | 6 |
| Impact precision / recall | 100% / 100% | 100% / 100% |
| Uncertain triples kept for review | 11 | 9 |
| Duplicates prevented | 2/2 | 2/2 |
| Complete evidence | 29/31 | 17/19 |
| Median processing time | 2.4368 ms | 2.2796 ms |

Extraction excludes organisation membership and advisory edges. Accuracy requires the correct state for every expected pair. Impact scores compare distinct potential-impact triples. Review cases are counted separately. Evidence completeness requires a source, time, identifier, record and resolved endpoint without an explicit missing declaration. Conflicting evidence can be complete. Both scenarios lack a referenced HR component. The demo lacks analytics evidence and the held variant lacks HR evidence. No extra, missed or misclassified pairs or impact triples were observed. The [report](../evaluation/supply-results.json) records these sets and cycle membership. Medians cover 25 in-process builds including fixture reads and graph analysis, excluding SQL, HTTP and browser rendering.
