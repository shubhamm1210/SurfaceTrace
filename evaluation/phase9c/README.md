# Phase 9C independent offline evaluation

18 December 2026 · Windows CPU · Ollama 0.40.23

**The model did not improve classification.** On the 14 held-out fictional cases the engine already scored 14/14. MiniLM improved retrieval on this small sample. The model frequently abstained, missed required evidence or repeated citations. Keep the engine authoritative.

## Test design

The [inputs](cases.jsonl) contain two development and 14 held-out cases. The [worksheet](worksheet.csv) gives expected classes and one-based supporting record numbers. Each host uses a different fictional domain. Identity roles follow the existing violet, partner and other vocabulary. Development and held-out cases share rule types. These are small author-designed examples, without independent human adjudication or statistical power to establish general effectiveness.

The runner reads the worksheet only after all predictions. Prompts receive plain evidence and the task's complete class vocabulary. No expected class, family description, split, engine result or case ID enters the model prompt. Each retrieval query searches its own two-to-four-record packet after exact duplicate removal. Only two query templates are tested. This measures selection within an analyst's case and does not estimate search accuracy across a full organisation.

## Classification

The [held-out report](held-v1.json) includes original normalized responses, response hashes, context maps, validated outputs, final outcomes, per-class precision and recall and measured times. [Development results](dev-v1.json) are separate. A rejected or missing proposal counts as a miss in raw scoring unless its original class was recoverable and correct. Raw explicit abstention is a separate non-class and maps to unknown in the standalone fallback.

| Method | Original correct / 14 | Original macro-F1 | Final correct / 14 | Final macro-F1 |
|---|---:|---:|---:|---:|
| Deterministic | 14 | 1.000 | 14 | 1.000 |
| Qwen alone | 7 | 0.370 | 8 | 0.381 |
| Hybrid | 7 | 0.370 | 14 | 1.000 |
| Hybrid with MiniLM | 3 | 0.262 | 14 | 1.000 |

Macro-F1 averages the seven represented classes across both tasks, sharing the unknown class. The experimental hybrid reuses the same plain proposals as standalone. It accepts a validated alternative on unknown engine cases only. This route never updates application decisions. The plain hybrid made no corrections or regressions. The retrieval route issued ten calls and skipped four empty selections. It also made no corrections or regressions. A perfect hybrid score here reflects the rules.

| Measure | Plain | With retrieval |
|---|---:|---:|
| Unknown or explicit abstention / responses | 12/14 | 7/10 |
| Definitive proposals / cases | 2/14 | 3/14 |
| Disagreements / responses | 6/14 | 6/10 |
| Validation rejection / responses | 0/14 | 8/10 |
| Missing, rejected or explicit abstention / cases | 1/14 | 13/14 |
| Valid citation sets / responses offering citations | 13/13 | 2/5 |
| Unsupported definitive proposals / definitive proposals | 0/2 | 3/3 |
| Uncached generation median / P95 | 4621 / 7653 ms (14) | 3655 / 19436 ms (10) |
| Application cache hit median / P95 | 0.03 / 0.06 ms (14) | 0.04 / 0.04 ms (2) |

A definitive proposal requires a class other than unknown or abstain. Support requires both the correct label and the complete worksheet evidence set, with no extra citations. This is a strict proxy for support, not a free-text entailment assessment. Fallback counts exclude retaining a known engine class by policy. Cache misses clear the Python generation cache and may still benefit from resident models and Ollama prefix reuse. They exclude embedding and database work. P95 uses nearest rank. No machine cold boot was measured.

## Retrieval

| Method | Cases | Precision@2 | Recall@2 | MRR@2 | NDCG@2 |
|---|---:|---:|---:|---:|---:|
| Lexical, cutoff 0.25 | 14 | 0.000 | 0.000 | 0.000 | 0.000 |
| MiniLM, cutoff 0.25 | 14 | 0.393 | 0.429 | 0.714 | 0.493 |
| Lexical, positive overlap | 14 | 0.464 | 0.536 | 0.786 | 0.592 |
| MiniLM, top two | 14 | 0.679 | 0.821 | 0.893 | 0.819 |

Lexical uses inverse-frequency weighted query overlap. Semantic uses maximum normalized passage similarity. The scores are on different scales. The common cutoff suppressed every lexical result. The separate [ranking sensitivity check](ranking-v1.json) removes the cutoff and excludes zero-overlap lexical ties. It was added after observing the suppressed baseline. Neither the original run nor the prompts were changed. Empty slots count as misses for precision. Reciprocal rank is zero if neither record is relevant.

## Case review

- In c3 and c9, MiniLM without a cutoff retrieved both declarations while lexical search found one. On c8 it missed the association and returned noise. On c10 it retrieved the embedded instruction alongside a declaration.
- Plain Qwen correctly proposed production for c11 and QA for c13 with the expected evidence. Both agreed with deterministic decisions. It missed consistent ownership in c3 and the development declaration in c15.
- The retrieval route rejected five unknown answers without citations and three definitive answers with repeated citation numbers. In c12 it saw only a QA tier, missed the conflicting explicit declaration and proposed QA. The rejected response was retained separately from the final unknown decision.
- The [legacy replay](legacy-replay-v1.json) used the pre-edit evaluator. All six invoked retrieval cases cited the policy guide. Those citations violated validation. Historical raw responses were unavailable.

## Live application checks

The following five Chrome observations used real loopback generation and the isolated PostgreSQL workspace. They are separate from the held-out comparison. Times measure generation calls and exclude search and page rendering.

| Drawer | Observed response | Generation ms |
|---|---|---:|
| Priority | Selected exposure, cited the policy and displayed its recorded 20 points | 2512.97 |
| Ownership | Unknown, with conflicting declarations visible | 2685.34 |
| Environment | UAT, matching the explicit declaration | 2765.81 |
| Technology | Explicit abstention, saved declaration retained | 2745.78 |
| Advisory | Insufficient evidence, with conflicting versions retained | 3344.80 |

An earlier risk trial selected exposure with no supporting citation and was rejected. The application now constrains the selected summary to one citation and checks that it identifies the chosen field. No score, evidence or permission was changed by these reviews. A cited choice still needs analyst judgment. In particular, selecting exposure does not mean it was the highest contributor.

Both lexical and semantic database searches returned three candidates for “Software package version conflict” and zero for an unrelated gardening question. These are smoke checks only. No relevance labels were assigned to those full-workspace queries.

See [architecture, installation and verification](../../docs/phase9c-ai-reliability.md) for reproduction and operational limits.
