import React, { useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, Search, FileText } from "lucide-react";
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
  const sources = React.useRef(null);
  function reveal(key) {
    const group = sources.current;
    group.open = true;
    const source = Array.from(group.querySelectorAll("[data-ref]")).find(
      (n) => n.dataset.ref === key,
    );
    if (source) {
      source.focus();
      source.scrollIntoView({ block: "nearest" });
    }
  }
  const reference = (key) => (
    <button
      className="reference"
      type="button"
      onClick={() => reveal(key)}
      title={key}
    >
      Source {key.slice(0, 8)}
    </button>
  );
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
      <div className="reviewHead">
        <BookOpen />
        <div>
          <strong>Analyst review · {kind}</strong>
          <p>
            {data?.available
              ? data.model + " · Available"
              : error || data
                ? "Model unavailable · engine retained"
                : "Checking model…"}
          </p>
        </div>
        <button disabled={busy} onClick={inspect}>
          {busy ? "Reviewing…" : "Explain " + kind}
        </button>
      </div>
      {!busy && result && (
        <div role="status" className="assessment">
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
                  {fact.text} {reference(fact.id)}
                </p>
              ))}
              {result.summary ? (
                <p>
                  <b>AI-selected summary</b> · {result.summary.text}{" "}
                  {reference(result.summary.evidence_id)}{" "}
                  {result.summary.action}
                </p>
              ) : ai ? (
                <>
                  <p>
                    <b>AI interpretation</b> · {ai.proposed_classification}
                  </p>
                  <p>
                    {ai.explanation} {ai.review_action}
                    {ai.evidence_ids.map((key) => (
                      <React.Fragment key={key}>
                        {reference(key)}
                      </React.Fragment>
                    ))}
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
                  No validated proposal.{" "}
                  {result.status === "Model abstained"
                    ? "The model declined to classify this evidence."
                    : result.status === "Output rejected"
                      ? "The response failed the structure or citation checks."
                      : "The deterministic assessment remains available."}
                </p>
              )}
              {result.review_required && (
                <p>
                  <b>Human review required</b> · Check the original observations
                  before acting.
                </p>
              )}
              <details ref={sources}>
                <summary>Source evidence ({result.documents.length})</summary>
                {result.documents.map((d) => (
                  <p key={d.id} data-ref={d.id} tabIndex={-1}>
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
      <summary>
        <Search /> <span>Search local evidence</span>
        <small>Observations and advisories</small>
      </summary>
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
      {busy && <p role="status">Searching the saved inventory…</p>}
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
          <div className="resultTitle">
            <FileText />
            <strong>{d.asset || d.id}</strong>
            <small>{d.source.split(":")[0]}</small>
            <span>{d.method}</span>
          </div>
          <p className="snippet">{d.text}</p>
          <small>{d.observed}</small>
          <details>
            <summary>Inspect source</summary>
            <p>
              {d.id} · {d.source}
            </p>
            <p>{d.text}</p>
            <small>SHA-256 {d.sha256}</small>
            {!d.id.startsWith("CVE-") && (
              <Link to={"/evidence?q=" + d.id}>Open evidence record</Link>
            )}
          </details>
        </article>
      ))}
    </details>
  );
}
