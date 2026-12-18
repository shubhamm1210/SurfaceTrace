import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useResource } from "../hooks/useResource";
import { Table } from "../components/Table";
import { Modal, State } from "../components/Common";
import { Fields } from "../components/Details";
import { utc } from "../utils/data";
import { Graph } from "./Supply";
import "./monitoring.css";

const time = (t) => (t ? utc(t) : "—");
const columns = (map) =>
  Object.entries(map).map(([accessorKey, header]) => ({ accessorKey, header }));
export function Relationships({ version }) {
  const { data, error } = useResource("/relationships", version);
  const [focus, set] = useState("checkout"),
    [path, route] = useState([]);
  if (!data) return <State error={error} loading={!error} />;
  return (
    <>
      <div className="panel chainBar monitorTools">
        <strong>
          {data.nodes.length} nodes · {data.edges.length} relationships
        </strong>
        <select
          aria-label="Dependency path"
          value={
            path.length
              ? data.paths.findIndex((p) => p.path.join() === path.join())
              : ""
          }
          onChange={(e) => {
            const trail = data.paths[e.target.value]?.path || [];
            route(trail);
            set(trail[0] || "checkout");
          }}
        >
          <option value="">Highlight a service path</option>
          {data.paths.map((p, i) => (
            <option key={i} value={i}>
              {p.label}
            </option>
          ))}
        </select>
        <Link to="/vendors">Providers</Link>
        <Link to="/priorities">Risk queue</Link>
      </div>
      <Graph
        key={focus + path.join()}
        data={data}
        path={path}
        focus={focus}
        setFocus={(id) => {
          set(id);
          route([]);
        }}
      />
    </>
  );
}

function Schedule({ settings: s, send, busy }) {
  const [seconds, set] = useState(s.seconds),
    [external, allow] = useState(s.external);
  const save = (enabled) =>
    send("settings", { enabled, external, seconds: Number(seconds) });
  const invalid =
    !Number.isInteger(Number(seconds)) || seconds < 10 || seconds > 604800;
  return (
    <section className="panel monitorTools">
      <div className="chainBar">
        <span className="badge">{s.enabled ? "Enabled" : "Disabled"}</span>
        <strong>Local schedule</strong>
        <span>Last run · {time(s.last)}</span>
        <span>Next · {time(s.next)}</span>
      </div>
      <div className="chainBar">
        <label>
          Interval in seconds{" "}
          <input
            type="number"
            min="10"
            max="604800"
            value={seconds}
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <label>
          <input
            type="checkbox"
            checked={external}
            onChange={(e) => allow(e.target.checked)}
          />{" "}
          Allow public advisory sync
        </label>
        <button disabled={busy || invalid} onClick={() => save(s.enabled)}>
          Save settings
        </button>
        <button
          disabled={busy || (!s.enabled && invalid)}
          onClick={() =>
            s.enabled
              ? send("settings", {
                  ...{ seconds: s.seconds, external: s.external },
                  enabled: false,
                })
              : save(true)
          }
        >
          {s.enabled ? "Disable schedule" : "Enable schedule"}
        </button>
      </div>
      <p>
        {invalid
          ? "Choose 10–604800 whole seconds."
          : s.external
            ? "Public sync permitted on scheduled runs, at most hourly."
            : "Local observations only. Public advisory sync is off."}{" "}
        Manual runs stay offline.
      </p>
    </section>
  );
}

export default function Monitoring({ refresh, version }) {
  const [params] = useSearchParams();
  const observed = params.get("scope") === "observed";
  const { data, error } = useResource("/monitoring", version);
  const [tab, select] = useState("Timeline"),
    [row, pick] = useState(null),
    [msg, notify] = useState(""),
    [busy, wait] = useState(false);
  async function send(path, body) {
    wait(true);
    notify("");
    try {
      const response = await fetch(
        (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000") +
          "/monitoring/" +
          path,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
      );
      if (!response.ok)
        throw Error(
          response.status === 409
            ? (await response.json()).detail
            : "Unable to save monitoring change.",
        );
      const result = await response.json();
      notify(
        body.mode
          ? result.status + " · " + result.events + " new events"
          : "Changes saved",
      );
      pick(null);
      refresh();
    } catch (e) {
      notify(e.message);
    } finally {
      wait(false);
    }
  }
  if (!data) return <State error={error} loading={!error} retry={refresh} />;
  const history = tab === "Runs";
  const latest = data.runs.find((r) => r.source_time);
  const rows = history
    ? data.runs.map((r) => ({
        ...r,
        date: time(r.started),
        processing:
          r.recalculated == null
            ? "—"
            : r.recalculated
              ? "Recalculated"
              : "Unchanged",
      }))
    : data.events
        .filter((e) => !observed || e.origin !== "Controlled replay")
        .filter((e) => tab === "Timeline" || e.relevant)
        .map((e) => ({ ...e, date: time(e.created) }));
  const option = (key, label) => [
    label,
    [...new Set(rows.map((r) => r[key]))].sort(),
  ];
  return (
    <>
      <div className="runSummary">
        <strong>
          {latest
            ? "Last successful run · " + time(latest.finished)
            : "No completed run"}
        </strong>
        <span>{latest?.mode}</span>
        <span>
          {
            data.events.filter(
              (e) =>
                e.kind === "Stale" &&
                e.status === "Open" &&
                e.origin !== "Controlled replay",
            ).length
          }{" "}
          open freshness warnings
        </span>
      </div>
      <Schedule settings={data.settings} send={send} busy={busy} />
      <div className="chainBar monitorActions">
        <button
          className="primary"
          disabled={busy}
          onClick={() => send("runs", { mode: "Manual" })}
        >
          Run locally
        </button>
        <button
          disabled={busy}
          onClick={() => send("runs", { mode: "Controlled replay" })}
        >
          Controlled replay
        </button>
        <Link to="/graph">Inspect graph</Link>
        <span>
          Oldest public source · {time(latest?.source_time)}{" "}
          {latest?.failures?.length ? " · Cached fallback" : ""}
        </span>
      </div>
      {msg && <p role="status">{msg}</p>}
      <div className="chainBar tabs">
        {["Timeline", "Alerts", "Runs"].map((t) => (
          <button key={t} aria-pressed={t === tab} onClick={() => select(t)}>
            {t}
          </button>
        ))}
      </div>
      {observed && <Link to="/monitoring">Include controlled replay</Link>}
      <Table
        key={tab}
        rows={rows}
        inspect={pick}
        columns={columns(
          history
            ? {
                date: "Started",
                mode: "Trigger",
                status: "Outcome",
                records: "Records",
                events: "New events",
                processing: "Priorities",
              }
            : {
                kind: "Event",
                entity: "Related record",
                origin: "Source",
                date: "Recorded",
                status: "Review",
              },
        )}
        options={
          history
            ? { mode: option("mode", "Trigger") }
            : {
                kind: option("kind", "Event type"),
                origin: option("origin", "Source"),
                status: option("status", "Review status"),
              }
        }
      />
      <p>
        Missing or stale evidence needs verification. It cannot establish
        removal, lower exposure or successful remediation.
      </p>
      {row && (
        <Modal
          drawer
          close={() => pick(null)}
          title={history ? "Execution details" : "Event evidence"}
        >
          {history ? (
            <pre>{JSON.stringify(row, null, 2)}</pre>
          ) : (
            <>
              <h2>{row.kind}</h2>
              <Fields
                items={{
                  Entity: row.entity,
                  Origin: row.origin,
                  Recorded: row.date,
                  Review: row.status,
                }}
              />
              <p>{row.uncertainty}</p>
              <div className="chainBar">
                {["Acknowledged", "Reviewed", "Open"]
                  .filter((s) => s !== row.status)
                  .map((status) => (
                    <button
                      key={status}
                      disabled={busy}
                      onClick={() => send("events/" + row.id, { status })}
                    >
                      {status === "Open"
                        ? "Reopen"
                        : status === "Reviewed"
                          ? "Mark reviewed"
                          : "Acknowledge"}
                    </button>
                  ))}
              </div>
              <h2>Previous observation</h2>
              <pre>
                {JSON.stringify(row.previous, null, 2) ?? "Unavailable"}
              </pre>
              <h2>Current observation</h2>
              <pre>{JSON.stringify(row.current, null, 2) ?? "Unavailable"}</pre>
              <h2>Source reference</h2>
              <pre>{JSON.stringify(row.source, null, 2)}</pre>
              <Link
                to={
                  row.kind === "Priority"
                    ? "/priorities?record=" + row.entity
                    : row.origin.startsWith("Public")
                      ? "/threats"
                      : "/graph"
                }
              >
                Related records
              </Link>
            </>
          )}
        </Modal>
      )}
    </>
  );
}
