import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ShieldOff } from "lucide-react";
import { Metrics, State } from "../components/Common";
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
            <div key={k} className={"series " + k}>
              <i />
              {label(k)}
              {field === "environment" && (
                <div className="bar">
                  <div style={{ width: (100 * n) / rows.length + "%" }} />
                </div>
              )}
              <strong>{n}</strong>
              <span>{Math.round((100 * n) / rows.length)}%</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
export default function Overview({ rows, records }) {
  const { data } = useResource("/priorities/summary");
  const monitor = useResource("/monitoring");
  const names = new Map(rows.map((a) => [a.id, a.hostname]));
  return (
    <>
      <Metrics rows={rows} />
      {data?.missing?.length > 0 && (
        <p className="note" role="status">
          Fictional workspace setup is incomplete. From the backend directory,
          run <code>python initialize.py --demo</code> or{" "}
          {data.missing.join(", then ")}.
        </p>
      )}
      {data && (
        <div className="panel priorityCounts">
          {[
            ["Websites", "websites", "websites"],
            ["API operations", "operations", "apis"],
            ["Providers", "providers", "vendors"],
            ["Public advisories", "advisories", "threats"],
            ["Pending reviews", "open_reviews", "priorities"],
            ...(monitor.data ? [["Open events", "events", "monitoring"]] : []),
          ].map(([label, key, to]) => (
            <Link key={key} to={"/" + to}>
              {label}
              <strong>
                {key === "events"
                  ? monitor.data.events.filter(
                      (e) =>
                        e.status === "Open" &&
                        e.relevant &&
                        e.origin !== "Controlled replay",
                    ).length
                  : data[key]}
              </strong>
            </Link>
          ))}
        </div>
      )}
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
