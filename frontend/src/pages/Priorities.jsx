import React, { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Table } from "../components/Table";
import { Modal, State } from "../components/Common";
import { Fields } from "../components/Details";
import { Assistance } from "../components/Assistance";
import { useResource } from "../hooks/useResource";
import { priorityPost } from "../services/api";
import { utc } from "../utils/data";
import "./priorities.css";

const score = (r) => r.score?.toFixed(2) ?? r.interval?.join(" – ") ?? "—";
const bands = [
  "Critical",
  "High",
  "Medium",
  "Low",
  "Review required",
  "Not applicable",
];
function Detail({ id, close, change, busy }) {
  const { data, error } = useResource("/priorities/" + id);
  const item = data?.history.at(-1);
  const evidence = item?.evidence;
  return (
    <Modal drawer title="Finding review" close={close}>
      {!data ? (
        <State error={error} loading={!error} />
      ) : (
        <>
          <h2>{item.host}</h2>
          <p>{item.category} · Synthetic inventory</p>
          <Fields
            items={{
              Priority: item.band,
              Score: score(item),
              Applicability: item.applicability,
              Confidence: item.confidence,
              Service: item.service,
              Importance: item.importance,
              Policy: item.policy.version,
              Calculated: utc(item.calculated),
              Exposure: evidence.website?.exposure || "Unknown",
              Environment:
                evidence.environment?.environment ||
                evidence.website?.environment ||
                "Unknown",
              Ownership:
                evidence.ownership?.classification || evidence.ownership,
            }}
          />
          <div className="chainBar">
            <label>
              Review status{" "}
              <select
                aria-label="Change status"
                value={data.status}
                disabled={busy}
                onChange={(e) => change(id, { status: e.target.value })}
              >
                {["Open", "Under review", "Acknowledged", "Resolved"].map(
                  (v) => (
                    <option key={v}>{v}</option>
                  ),
                )}
              </select>
            </label>
          </div>
          <p>
            Resolution records a workflow decision. Technical verification
            remains separate.
          </p>
          {item.factors.length > 0 && (
            <>
              <h2>Factor contributions</h2>
              <p>
                Points earned out of each policy weight. Unknown factors span
                their full weight.
              </p>
              {item.factors.map((f) => (
                <div className="factorLine" key={f.name}>
                  <span>{f.name}</span>
                  {f.value == null ? (
                    <span>Unknown</span>
                  ) : (
                    <progress max="1" value={f.value} />
                  )}
                  <strong>
                    {f.points?.toFixed(2) ?? "?"} / {f.weight}
                  </strong>
                </div>
              ))}
            </>
          )}
          <h2>Evidence gaps</h2>
          <p>{item.gaps.join(" · ") || "No missing policy inputs recorded."}</p>
          <h2>Recommended action</h2>
          <p>{item.remediation}</p>
          {item.advisory && (
            <>
              <h2>Public advisory</h2>
              <Fields
                items={{
                  Identifier: item.advisory,
                  Package: evidence.technology.purl,
                  Version: evidence.technology.version ?? "Unknown",
                  CVSS: evidence.public.nvd?.cvss?.score ?? "Unknown",
                  EPSS: evidence.public.epss
                    ? (100 * evidence.public.epss.probability).toFixed(3) + "%"
                    : "Unknown",
                  KEV: evidence.public.kev
                    ? evidence.public.kev.listed
                      ? "Listed"
                      : "Not listed"
                    : "Unknown",
                  Observed: utc(evidence.component.observed),
                  "EPSS date": evidence.public.epss?.date || "Unknown",
                  "Public changes": evidence.changes.length,
                }}
              />
              <p>{evidence.decision.reason}</p>
              <a
                href={"https://osv.dev/vulnerability/" + evidence.public.alias}
                target="_blank"
                rel="noreferrer"
              >
                View OSV advisory ↗
              </a>
            </>
          )}
          <div className="related">
            <Link to={"/evidence?q=" + item.host}>Source evidence</Link>
            <Link to="/graph">Relationship graph</Link>
          </div>
          <h2>Dependency evidence</h2>
          {item.paths.length ? (
            item.paths.map((p) => (
              <p key={p.root}>
                <b>
                  {p.service} · {p.importance}
                </b>
                <br />
                {p.path.join(" → ")} {p.providers.join(", ")}{" "}
                {p.gaps.join(" · ")}
              </p>
            ))
          ) : (
            <p>No linked service path recorded.</p>
          )}
          <details className="chainProof">
            <summary>Evidence and provenance</summary>
            <pre>{JSON.stringify(evidence, null, 2)}</pre>
          </details>
          <details className="chainProof">
            <summary>Calculation history ({data.history.length})</summary>
            {[...data.history].reverse().map((h) => (
              <p key={h.calculated}>
                {utc(h.calculated)} · {h.policy.version} · {h.band} · {score(h)}{" "}
                · {h.applicability}
              </p>
            ))}
          </details>
          <Assistance kind="priority" id={id} />
        </>
      )}
    </Modal>
  );
}
export default function Priorities({ version, refresh }) {
  const { data, error } = useResource("/priorities", version);
  const location = useLocation();
  const [selected, pick] = useState(() =>
      new URLSearchParams(location.search).get("record"),
    ),
    [msg, notify] = useState(""),
    [busy, wait] = useState(false);
  async function change(key, body) {
    wait(true);
    try {
      const r = await priorityPost(key, body);
      pick(null);
      notify(
        key === "runs" ? r.count + " records assessed" : "Review status saved",
      );
      refresh();
    } catch (error) {
      notify(error.message || "Unable to save. Check the local API.");
      pick(null);
    } finally {
      wait(false);
    }
  }
  if (!data || error)
    return <State loading={!error} error={error} retry={refresh} />;
  const focus = new URLSearchParams(location.search).get("focus");
  const rows = data.map((r) => ({
    ...r,
    label: r.advisory || r.host,
    display: score(r),
  }));
  const option = (key, label) => [
    label,
    [...new Set(rows.map((r) => r[key]))].sort(),
  ];
  return (
    <>
      <section className="panel sectionTitle discovery">
        <span className="badge">Prototype policy</span>
        <strong>Remediation queue</strong>
        <button
          disabled={busy}
          className="primary"
          onClick={() => change("runs", { fixture: "violet-v1" })}
        >
          {busy ? "Calculating…" : "Calculate priorities"}
        </button>
      </section>
      {msg && <p role="status">{msg}</p>}
      {rows.length ? (
        <>
          <section className="panel priorityCounts">
            {bands.map((b) => (
              <Link
                key={b}
                to={"/priorities?band=" + encodeURIComponent(b)}
                className={"band " + b}
              >
                {b}
                <strong>{rows.filter((r) => r.band === b).length}</strong>
              </Link>
            ))}
          </section>
          {location.search && <Link to="/priorities">Show all priorities</Link>}
          <Table
            key={location.search}
            rows={
              focus === "pending"
                ? rows.filter(
                    (r) =>
                      r.status !== "Resolved" && r.band !== "Not applicable",
                  )
                : focus === "urgent"
                  ? rows.filter(
                      (r) =>
                        ["Critical", "High"].includes(r.band) &&
                        r.status !== "Resolved",
                    )
                  : rows
            }
            inspect={(r) => pick(r.id)}
            columns={Object.entries({
              label: "Record",
              band: "Priority",
              display: "Score / range",
              service: "Service",
              category: "Category",
              applicability: "Applicability",
              status: "Review",
            }).map(([accessorKey, header]) => ({
              accessorKey,
              header,
              meta:
                accessorKey === "label"
                  ? { subtitle: (r) => (r.advisory ? r.host : null) }
                  : undefined,
            }))}
            options={{
              band: ["Priority", bands],
              category: option("category", "Category"),
              service: option("service", "Business service"),
              applicability: option("applicability", "Applicability"),
              status: option("status", "Review status"),
            }}
          />
          <p>
            Points express a local policy preference, not an attack probability.
            Ranges reflect missing inputs. Unaffected records are excluded from
            scoring.
          </p>
        </>
      ) : (
        <State>Calculate priorities to create the local evidence queue.</State>
      )}
      {rows.some((r) => r.id === selected) && (
        <Detail
          id={selected}
          busy={busy}
          change={change}
          close={() => pick(null)}
        />
      )}
    </>
  );
}
