import React, { useState } from "react";
import { useResource } from "../hooks/useResource";

async function post(path, body) {
  const response = await fetch(
    (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000") +
      "/assistance/" +
      path,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(190000),
    },
  );
  if (!response.ok) throw Error();
  return response.json();
}

export function Assistance({ kind, id }) {
  const { data, error } = useResource("/assistance/health");
  const [result, set] = useState(null);
  const [busy, wait] = useState(false);
  const ai = result?.recommendation;
  async function inspect() {
    wait(true);
    try {
      set(await post("review", { id, kind, explain: true }));
    } catch {
      set({ status: "Review unavailable · original decision retained" });
    } finally {
      wait(false);
    }
  }
  return (
    <section className="localReview" style={{ overflowWrap: "anywhere" }}>
      <strong>Local review · {kind}</strong>
      <p>
        {data?.available
          ? data.model + " · Available"
          : error || data
            ? "Model unavailable · engine retained"
            : "Checking model…"}
      </p>
      <button disabled={busy} onClick={inspect}>
        {busy ? "Reviewing…" : "Explain " + kind}
      </button>
      {result && (
        <div role="status">
          <p>
            {result.status}{" "}
            {result.latency_ms != null && " · " + result.latency_ms + " ms"}{" "}
            {result.cached && " · Cached"}
            {result.elapsed_ms != null &&
              " · Request " + result.elapsed_ms + " ms"}
          </p>
          {result.deterministic && (
            <>
              <p>
                <b>Saved assessment</b> · {result.deterministic.classification}
              </p>
              <p>{result.deterministic.explanation}</p>
              {result.deterministic.conflicts.length > 0 && (
                <p>
                  <b>Conflicting observations</b> ·{" "}
                  {result.deterministic.conflicts.join(", ")}
                </p>
              )}
              {result.deterministic.missing.length > 0 && (
                <p>
                  <b>Missing support</b> ·{" "}
                  {result.deterministic.missing.join(", ")}
                </p>
              )}
              {result.facts?.map((fact) => (
                <p key={fact.id}>
                  {fact.text} <small>Source {fact.id.slice(0, 8)}</small>
                </p>
              ))}
              {result.summary ? (
                <p>
                  <b>AI-selected summary</b> · {result.summary.text} [
                  {result.summary.evidence_id.slice(0, 8)}]{" "}
                  {result.summary.action}
                </p>
              ) : ai ? (
                <>
                  <p>
                    <b>AI interpretation</b> · {ai.proposed_classification}
                  </p>
                  <p>
                    {ai.explanation} {ai.review_action}
                  </p>
                  {result.focus && (
                    <p>
                      <b>Model-selected evidence</b> ·{" "}
                      {result.facts.find((f) => f.id === result.focus)?.text} [
                      {result.focus.slice(0, 8)}]
                    </p>
                  )}
                  <p>
                    References checked against supplied records. The
                    interpretation remains unverified.
                  </p>
                </>
              ) : (
                <p>
                  No validated proposal. The saved assessment remains in effect.
                </p>
              )}
              {result.review_required && (
                <p>
                  <b>Human review required</b> · Check the original observations
                  before acting.
                </p>
              )}
              <details>
                <summary>Source evidence ({result.documents.length})</summary>
                {result.documents.map((d) => (
                  <p key={d.id}>
                    <b>
                      {(ai?.evidence_ids.includes(d.id) ||
                        result.summary?.evidence_id === d.id) &&
                        "Cited · "}
                      {d.id}
                    </b>{" "}
                    · {d.source} · {d.observed}
                    <br />
                    {d.text}
                  </p>
                ))}
              </details>
            </>
          )}
        </div>
      )}
    </section>
  );
}

export function EvidenceSearch() {
  const [terms, change] = useState(""),
    [results, set] = useState(undefined),
    [busy, wait] = useState(false);
  async function search(e) {
    e.preventDefault();
    wait(true);
    try {
      set(await post("search", { terms, mode: "auto" }));
    } catch {
      set(null);
    } finally {
      wait(false);
    }
  }
  return (
    <details className="panel sourceStatus localReview">
      <summary>Search local evidence</summary>
      <p>
        Search fictional workspace evidence and cached public advisories.
        Similarity alone does not verify a claim.
      </p>
      <form onSubmit={search}>
        <input
          aria-label="Evidence query"
          required
          minLength={2}
          maxLength={140}
          placeholder="Conflicting package versions"
          value={terms}
          onChange={(e) => change(e.target.value)}
        />
        <button disabled={busy}>{busy ? "Searching…" : "Find evidence"}</button>
      </form>
      {results?.length === 0 && (
        <p role="alert">
          No relevant evidence found. Try a specific asset or product.
        </p>
      )}
      {results === null && (
        <p role="alert">
          Search unavailable. Check the local model and use plain search terms.
        </p>
      )}
      {results?.map((d) => (
        <article key={d.id}>
          <strong>{d.id}</strong> · {d.method} · {d.observed}
          <p>{d.text}</p>
          <small>
            {d.source} · SHA-256 {d.sha256}
          </small>
        </article>
      ))}
    </details>
  );
}
