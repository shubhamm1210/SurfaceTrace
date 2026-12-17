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
      set({ status: "Unavailable · original decision retained" });
    } finally {
      wait(false);
    }
  }
  return (
    <section className="localReview">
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
          </p>
          {result.deterministic && (
            <p>
              <b>Engine</b> · {result.deterministic.classification}
            </p>
          )}
          {ai && (
            <>
              <p>
                <b>AI recommendation</b> · {ai.proposed_classification}
              </p>
              <p>{ai.review_action}</p>
              <p>
                <b>Engine rationale</b> · {ai.explanation}
              </p>
              <p>Missing · {ai.missing.join(", ") || "None recorded"}</p>
              <p>Conflicts · {ai.conflicts.join(", ") || "None recorded"}</p>
              <details>
                <summary>Checked evidence ({ai.evidence_ids.length})</summary>
                {result.documents.map((d) => (
                  <p key={d.id}>
                    <b>{d.id}</b> · {d.source}
                    <br />
                    {d.text}
                  </p>
                ))}
                <p>{result.guide.text}</p>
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
    [results, set] = useState([]),
    [busy, wait] = useState(false);
  async function search(e) {
    e.preventDefault();
    wait(true);
    try {
      set(await post("search", { terms }));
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
        Semantic matches from synthetic observations, review policy and cached
        advisories.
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
      {!results && (
        <p role="alert">
          Search unavailable. Check the local model and use plain search terms.
        </p>
      )}
      {results?.map((d) => (
        <article key={d.id}>
          <strong>{d.id}</strong> · {d.observed}
          <p>{d.text}</p>
          <small>
            {d.source} · SHA-256 {d.sha256}
          </small>
        </article>
      ))}
    </details>
  );
}
