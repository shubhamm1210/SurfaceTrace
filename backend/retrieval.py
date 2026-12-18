"""Offline search. Rank whole records by their best matching passage."""
from math import log
import re

import os


def unique(docs):
    seen = set()
    for doc in docs:
        key = (doc["source"], doc["sha256"])
        if key not in seen:
            seen.add(key)
            yield doc


EMBED_BYTES = max(32, min(192, int(os.getenv("AI_EMBED_BYTES", "192"))))


def passages(text, budget=EMBED_BYTES):
    # The embedding model has a small context. Preserve the tail, even on long fields.
    chunk = ""
    for word in re.findall(r"\S+\s*|\s+", text):
        if len((chunk + word).encode()) > budget and chunk:
            yield chunk
            chunk = ""
        for char in word:
            if len((chunk + char).encode()) > budget:
                yield chunk
                chunk = ""
            chunk += char
    if chunk:
        yield chunk


def tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - {
        "the", "is", "a", "of", "and", "what", "who", "for", "in", "which", "to"}


def search(query, docs, version=None, count=3, threshold=0.25):
    docs = list(unique(docs))
    if not docs or not tokens(query):
        return []
    if version is None:
        words = [tokens(d["text"]) for d in docs]
        weights = {w: log(1 + len(words)/(1 + sum(w in s for s in words)))
                   for w in tokens(query)}
        scores = [sum(weights[w] for w in sorted(weights.keys() & s)) / sum(weights.values())
                  for s in words]
    else:
        from local_ai import vectors
        query_vector = vectors(version, tuple(passages(query))).mean(axis=0)
        pieces = [(i, part) for i, d in enumerate(docs) for part in passages(d["text"])]
        scores = [-1.] * len(docs)
        for start in range(0, len(pieces), 16):
            batch = pieces[start:start+16]
            matrix = vectors(version, tuple(part for _, part in batch))
            for (i, _), score in zip(batch, matrix @ query_vector):
                scores[i] = max(scores[i], float(score))
    order = sorted(range(len(docs)), key=lambda i: -scores[i])
    return [dict(docs[i], similarity=round(scores[i], 5)) for i in order
            if scores[i] >= threshold][:count]
