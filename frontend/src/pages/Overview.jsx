import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ShieldOff } from "lucide-react";
import { State } from "../components/Common";
import { useResource } from "../hooks/useResource";
import { count, label, utc } from "../utils/data";
function Distribution({ rows, field, title }) {
  const items = [...new Set(rows.map((a) => a[field]))]
    .map((k) => [k, count(rows, field, k)])
    .sort((a, b) => b[1] - a[1]);
  let offset = 0;
  return (
    <section className="panel chart">
      <h2>{title}</h2>
      <div className="plot">
        {field === "ownership" && (
          <svg viewBox="0 0 120 120" aria-hidden="true">
            {items.map(([k, n]) => {
              const part = (100 * n) / rows.length,
                start = offset;
              offset += part;
              return (
                <circle
                  className={k}
                  key={k}
                  cx="60"
                  cy="60"
                  r="49"
                  pathLength="100"
                  strokeDasharray={part + " " + (100 - part)}
                  strokeDashoffset={-start}
                  transform="rotate(-90 60 60)"
                />
              );
            })}
            <text x="60" y="59">
              {rows.length}
            </text>
            <text x="60" y="74">
              Assets
            </text>
          </svg>
        )}
        <div className="legend">
          {items.map(([k, n]) => (
            <Link
              key={k}
              to={
                "/assets?" +
                (field === "ownership" ? "relation" : "env") +
                "=" +
                encodeURIComponent(label(k))
              }
              className={"series " + k}
            >
              <i />
              {label(k)}
              {field === "environment" && (
                <div className="bar">
                  <div style={{ width: (100 * n) / rows.length + "%" }} />
                </div>
              )}
              <strong>{n}</strong>
              <span>{Math.round((100 * n) / rows.length)}%</span>
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}
export default function Overview({ rows, records, version }) {
  const { data } = useResource("/priorities/summary", version);
  const risks = useResource("/priorities", version);
  const sites = useResource("/inventory/websites", version);
  const providers = useResource("/supply/providers", version);
  const monitor = useResource("/monitoring", version);
  const latest = monitor.data?.runs.find(
    (r) => r.source_time && r.mode !== "Controlled replay",
  );
  const names = new Map(rows.map((a) => [a.id, a.hostname]));
  return (
    <>
      {data?.missing?.length > 0 && (
        <p className="note" role="status">
          Fictional workspace setup is incomplete. From the backend directory,
          run <code>python initialize.py --demo</code> or{" "}
          {data.missing.join(", then ")}.
        </p>
      )}
      {data && (
        <div className="posture panel">
          {[
            [
              "Pending reviews",
              data.open_reviews,
              "/priorities?focus=pending",
              "Review queue",
            ],
            [
              "High or critical",
              risks.data?.filter(
                (r) =>
                  ["Critical", "High"].includes(r.band) &&
                  r.status !== "Resolved",
              ).length,
              "/priorities?focus=urgent",
              "Unresolved",
            ],
            [
              "External sites",
              sites.data?.filter((s) => s.exposure === "external").length,
              "/websites?observation=External",
              "Observed exposure",
            ],
            [
              "Untracked assets",
              count(rows, "tracked", false),
              "/assets?tracking=Untracked",
              "Inventory gaps",
            ],
            [
              "Shared providers",
              providers.data?.filter((p) => p.concentration > 1).length,
              "/vendors?focus=shared",
              "Multiple services",
            ],
          ].map(([title, value, to, caption]) => (
            <Link key={title} to={to}>
              <span>
                {title}
                <ArrowRight />
              </span>
              <strong>{value ?? "—"}</strong>
              <small>{caption}</small>
            </Link>
          ))}
        </div>
      )}
      <div className="brief">
        <section className="panel">
          <div className="sectionTitle">
            <h2>Priority findings</h2>
            <Link to="/priorities">
              Risk queue <ArrowRight />
            </Link>
          </div>
          {risks.data?.some(
            (r) => r.status !== "Resolved" && r.band !== "Not applicable",
          ) ? (
            risks.data
              .filter(
                (r) => r.status !== "Resolved" && r.band !== "Not applicable",
              )
              .slice(0, 4)
              .map((r) => (
                <Link
                  className="briefRow"
                  key={r.id}
                  to={"/priorities?record=" + r.id}
                >
                  <span className={"scoreMark " + r.band}>
                    {r.score?.toFixed(1) ?? "—"}
                  </span>
                  <span>
                    {r.advisory || r.category}
                    <small>{r.host}</small>
                  </span>
                  <span>
                    {r.service}
                    <small>{r.status}</small>
                  </span>
                  <ArrowRight />
                </Link>
              ))
          ) : (
            <State error={risks.error} loading={!risks.data}>
              No open findings to review.
            </State>
          )}
        </section>
        <section className="panel">
          <div className="sectionTitle">
            <h2>Monitoring changes</h2>
            <Link to="/monitoring">
              Timeline <ArrowRight />
            </Link>
          </div>
          {monitor.data?.events.some(
            (e) => e.origin !== "Controlled replay",
          ) ? (
            Object.entries(
              monitor.data.events
                .filter((e) => e.origin !== "Controlled replay")
                .reduce((map, e) => {
                  (map[e.kind] ??= []).push(e);
                  return map;
                }, {}),
            )
              .slice(0, 4)
              .map(([kind, events]) => (
                <Link
                  className="briefRow event"
                  key={kind}
                  to={
                    "/monitoring?scope=observed&kind=" +
                    encodeURIComponent(kind)
                  }
                >
                  <span>
                    {kind}
                    <small>
                      {events[0].origin} · {utc(events[0].created).slice(0, 10)}
                    </small>
                  </span>
                  <b>{events.length}</b>
                  <ArrowRight />
                </Link>
              ))
          ) : (
            <State error={monitor.error} loading={!monitor.data}>
              No saved changes.
            </State>
          )}
          {latest && (
            <div className="briefRow">
              <span>
                Last successful run
                <small>
                  {latest.mode} · {utc(latest.finished)}
                </small>
              </span>
            </div>
          )}
          {data && (
            <div className="crossLinks">
              <Link to="/threats">{data.advisories} public advisories</Link>
              <Link to="/apis">{data.operations} API operations</Link>
            </div>
          )}
        </section>
      </div>
      {rows.length ? (
        <div className="charts">
          <Distribution
            rows={rows}
            field="ownership"
            title="Ownership distribution"
          />
          <Distribution
            rows={rows}
            field="environment"
            title="Environment distribution"
          />
        </div>
      ) : (
        <State>No assets available.</State>
      )}
      <section className="panel">
        <div className="sectionTitle">
          <h2>Recent evidence</h2>
          <Link to="/evidence">
            View all evidence <ArrowRight />
          </Link>
        </div>
        {records.length ? (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {["Asset", "Source", "Type", "Observed", "Data"].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[...records]
                  .sort(
                    (a, b) =>
                      Date.parse(b.observed_at) - Date.parse(a.observed_at),
                  )
                  .slice(0, 5)
                  .map((r) => (
                    <tr key={r.id}>
                      <td>{names.get(r.asset_id) || r.asset_id}</td>
                      <td>{r.source}</td>
                      <td>{r.evidence_type}</td>
                      <td>{utc(r.observed_at)}</td>
                      <td>{r.synthetic ? "Synthetic" : "Real"}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        ) : (
          <State>No evidence available.</State>
        )}
      </section>
      <p className="note">
        <ShieldOff />
        Active assessments are disabled for this workspace.
      </p>
    </>
  );
}
