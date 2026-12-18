"""Independent scoring of frozen Phase 9C predictions."""
from math import ceil, log2
from statistics import mean, median


def rate(hits, n):
    return dict(hits=hits, n=n, rate=round(hits/n, 5) if n else None)


def latency(values):
    return dict(n=len(values), median_ms=median(values) if values else None,
                p95_ms=sorted(values)[ceil(.95*len(values))-1] if values else None)


def classification(pairs):
    classes = sorted({label for label, _ in pairs})
    if not classes:
        return None
    metrics = {}
    for label in classes:
        tp = pairs.count((label, label))
        actual = sum(a == label for a, _ in pairs)
        predicted = sum(b == label for _, b in pairs)
        metrics[label] = dict(precision=rate(tp, predicted), recall=rate(tp, actual),
                              f1=2*tp/(actual+predicted))
    return dict(n=len(pairs), correct=sum(a == b for a, b in pairs),
                macro_f1=mean(m["f1"] for m in metrics.values()), classes=metrics,
                definitive=rate(sum(b not in (None,"unknown","abstain") for _, b in pairs),len(pairs)))


def retrieval_scores(rows, truth, method):
    scores = []
    for row in rows:
        if method not in row:
            continue
        required = set(truth[row["id"]]["relevant_ids"].split())
        hits = [i for i, ref in enumerate(row[method], 1) if ref in required]
        dcg = lambda ranks: sum(1/log2(i+1) for i in ranks)
        scores.append((len(hits)/2, len(hits)/len(required), 1/hits[0] if hits else 0,
                       dcg(hits)/dcg(range(1,min(2,len(required))+1))))
    return dict(n=len(scores), **dict(zip(("precision@2","recall@2","mrr@2","ndcg@2"),
                                          map(mean,zip(*scores)))))


def score(rows, truth):
    result = {m: retrieval_scores(rows, truth, m) for m in ("lexical","semantic")}
    expected = [truth[r["id"]]["expected"] for r in rows]
    result["engine"] = classification(list(zip(expected,[r["engine"] for r in rows])))
    if not any("plain" in r for r in rows):
        return result
    for mode, source in (("standalone","plain"),("hybrid","plain"),("hybrid_retrieval","retrieved")):
        outcomes, raw, calls = [], [], []
        supported = claims = disagreements = valid = cited = rejected = fallback = abstained = 0
        for row, label in zip(rows, expected):
            item = row.get(source, {})
            if item:
                calls.append(item)
            proposal = item.get("proposed")
            raw.append((label, proposal))
            abstained += proposal in ("unknown", "abstain")
            disagreements += proposal not in (None, "abstain", row["engine"])
            rejected += "raw_hash" in item and "validated" not in item
            refs = item.get("citations", [])
            required = set(truth[row["id"]]["relevant_ids"].split())
            cited += bool(item.get("numbers"))
            valid += bool(refs)
            if proposal not in (None, "unknown", "abstain"):
                claims += 1
                supported += proposal == label and set(refs) == required
            # Offline candidate route only. No worksheet data enters this decision.
            candidate = item.get("validated")
            if candidate in (None, "abstain"):
                fallback += 1
                candidate = "unknown" if mode == "standalone" else row["engine"]
            elif mode != "standalone" and row["engine"] != "unknown":
                candidate = row["engine"]
            outcomes.append((label,candidate))
            row.setdefault("outcomes", {})[mode] = candidate
        n = len(rows)
        returned = sum("raw_hash" in c for c in calls)
        result[mode] = dict(raw=classification(raw), final=classification(outcomes),
            attempts=len(calls), returned=returned, abstention=rate(abstained,returned),
            disagreement=rate(disagreements,returned), rejection=rate(rejected,returned),
            fallback=rate(fallback,n), citation_validity=rate(valid,cited),
            supported=rate(supported,claims), unsupported=rate(claims-supported,claims),
            uncached=latency([c["latency_ms"] for c in calls if "latency_ms" in c]),
            cached=latency([c["cached_ms"] for c in calls if "cached_ms" in c]))
    return result
