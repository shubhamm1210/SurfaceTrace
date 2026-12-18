import React, { useState } from "react";
import { Table } from "../components/Table";
import { Modal, State } from "../components/Common";
import { Fields } from "../components/Details";
import { Assistance } from "../components/Assistance";
import { useResource } from "../hooks/useResource";
import { threatPost } from "../services/api";
import { utc } from "../utils/data";

const percent = (v) => (v == null ? "Unknown" : (v * 100).toFixed(3) + "%");
const format = (value) =>
  value == null
    ? "Not recorded"
    : typeof value === "object"
      ? JSON.stringify(value)
      : String(value);
const freshness = (t) =>
  Date.now() - Date.parse(t) > 86400000 ? "Older than 24 h" : "Within 24 h";
const columns = (map) =>
  Object.entries(map).map(([accessorKey, header]) => ({ accessorKey, header }));
function Raw({ name, value }) {
  return (
    <details className="chainProof">
      <summary>{name}</summary>
      <pre>{JSON.stringify(value, null, 2)}</pre>
    </details>
  );
}

function Detail({ row, close, data, post, busy, replay }) {
  const key = row.advisory || row.id;
  const item = data.feed.records.find((x) => x.id === key);
  const points = Object.entries(data.trends[key] || {}).sort();
  return (
    <Modal
      drawer
      title={row.advisory ? "Change evidence" : "Advisory details"}
      close={close}
    >
      <h2>{key}</h2>
      <p>
        {replay
          ? "Synthetic replay · Constructed values"
          : "Public metadata · Fictional associations"}
      </p>
      {row.advisory && (
        <>
          <Fields
            items={{
              Change: row.category,
              Previous: format(row.previous),
              Current: format(row.current),
              Source: row.provider.toUpperCase(),
              Observed: utc(row.source.retrieved),
              Origin: row.origin,
            }}
          />
          {row.status && (
            <>
              <Fields
                items={{ Created: utc(row.created), Status: row.status }}
              />
              <div className="chainBar">
                {["Open", "Acknowledged", "Reviewed"]
                  .filter((v) => v !== row.status)
                  .map((status) => (
                    <button
                      key={status}
                      disabled={busy}
                      onClick={() => post("alerts/" + row.id, { status })}
                    >
                      {status === "Open"
                        ? "Reopen"
                        : status === "Reviewed"
                          ? "Mark reviewed"
                          : "Acknowledge"}
                    </button>
                  ))}
              </div>
            </>
          )}
          <h2>Fictional inventory</h2>
          {row.inventory.map((m) => (
            <section key={m.component}>
              <h3>
                {m.observation.host} · {m.component}
              </h3>
              <p>
                {m.previous || "No prior decision"} → {m.decision.state}
              </p>
              <p>{m.decision.reason}</p>
              <p>
                {[...m.decision.missing, ...m.decision.conflicts].join(" · ")}
              </p>
              {m.paths.map((p) => (
                <p key={p.service}>
                  <b>{p.service}</b> · {p.path.join(" → ")} {p.gaps.join(" · ")}
                </p>
              ))}
              <Raw name="Original observation" value={m.observation} />
            </section>
          ))}
          <Raw
            name="Snapshot provenance"
            value={{
              before: row.before,
              after: row.after,
              previous: row.prior_source,
              current: row.source,
            }}
          />
          {row.status && <Assistance kind="change" id={row.id} />}
        </>
      )}
      <h2>Latest catalogue record</h2>
      <Fields
        items={{
          Alias: item.alias,
          Package: item.purl,
          Modified: utc(item.modified),
          Status: item.nvd?.status || "Unknown",
          CVSS: item.nvd?.cvss?.score ?? "Unknown",
          KEV: item.kev
            ? item.kev.listed
              ? "Listed"
              : "Not listed"
            : "Unknown",
        }}
      />
      <h2>EPSS observations</h2>
      {points.map(([day, value], i) => (
        <p key={day}>
          {day} · {percent(value)}{" "}
          {i > 0 &&
            " · " + ((value - points[i - 1][1]) * 100).toFixed(3) + " pp"}
        </p>
      ))}
      {points.length < 2 && (
        <p>Two distinct score dates are required for a trend.</p>
      )}
      <Raw
        name="Affected versions and references"
        value={{
          ranges: item.ranges,
          fixes: item.fixes,
          withdrawn: item.withdrawn,
        }}
      />
      <Raw name="Provider evidence" value={item.as_of} />
    </Modal>
  );
}

export default function Threats({ version, refresh }) {
  const [series, change] = useState("public-v1"),
    [tab, select] = useState("Advisories"),
    [row, pick] = useState(null),
    [busy, wait] = useState(false),
    [msg, notify] = useState("");
  const { data, error } = useResource("/threats?series=" + series, version);
  const replay = series === "replay-v1";
  async function post(path, body) {
    wait(true);
    notify("");
    try {
      const result = await threatPost(path, body);
      pick(null);
      if (result.series) {
        change(result.series);
        select(result.series === "replay-v1" ? "Alerts" : "Advisories");
      }
      notify(
        body.status
          ? "Review saved"
          : body.action === "Sync providers"
            ? "Refresh recorded · Check provider outcomes"
            : "Snapshot history loaded",
      );
      refresh();
    } catch (error) {
      notify(error.message || "Request failed. Refresh to verify the latest saved state.");
    } finally {
      wait(false);
    }
  }
  const run = (action) => post("runs", { action });
  if (error || !data)
    return <State loading={!error} error={error} retry={refresh} />;
  const feed = data.feed;
  const records = feed?.records.map((r) => ({
    ...r,
    score: r.nvd?.cvss?.score ?? "Unknown",
    probability: percent(r.epss?.probability),
    membership: r.kev ? (r.kev.listed ? "Listed" : "Not listed") : "Unknown",
    modifiedAt: utc(r.modified),
  }));
  const events =
    feed &&
    (tab === "Changes" ? data.changes : data.alerts).map((r) => ({
      ...r,
      when: utc(r.created || r.source.retrieved),
      related: r.inventory.length,
      review: r.status || (r.relevant ? "Relevant" : "History only"),
    }));
  const rows = tab === "Advisories" ? records : events;
  const option = (k, label) => [
    label,
    [...new Set(rows.map((r) => r[k]))].sort(),
  ];
  const sources = Object.entries(feed?.sources || {});
  const oldest = records
    ?.flatMap((r) => Object.values(r.as_of).map((s) => s.retrieved))
    .sort()[0];
  return (
    <>
      <section className="sectionTitle discovery panel">
        <strong>
          {replay
            ? "Controlled replay · Synthetic values"
            : "Public advisory data"}
        </strong>
        <div className="chainBar">
          {replay ? (
            <button
              onClick={() => {
                change("public-v1");
                select("Advisories");
                notify("");
              }}
            >
              Public history
            </button>
          ) : (
            <>
              <button disabled={busy} onClick={() => run("Controlled replay")}>
                Controlled replay
              </button>
              {!feed && (
                <button disabled={busy} onClick={() => run("Load cache")}>
                  Load cache
                </button>
              )}
              <button
                className="primary"
                disabled={busy}
                onClick={() => run("Sync providers")}
              >
                {busy ? "Processing…" : "Sync providers"}
              </button>
            </>
          )}
        </div>
      </section>
      {msg && <p role="status">{msg}</p>}
      {!feed ? (
        <State>
          Load the bundled public snapshots offline or explicitly refresh the
          approved providers.
        </State>
      ) : (
        <>
          <div className="panel chainStats">
            {[
              ["Advisories", records.length],
              ["Snapshots", data.snapshots.length],
              ["Changes", data.changes.length],
              [
                "Open alerts",
                data.alerts.filter((a) => a.status === "Open").length,
              ],
            ].map(([label, n]) => (
              <div key={label}>
                {label}
                <strong>{n}</strong>
              </div>
            ))}
          </div>
          <details className="panel sourceStatus">
            <summary>
              {replay
                ? "Constructed evaluation events"
                : sources.filter(([, s]) => s.status === "ok").length +
                  " of " +
                  sources.length +
                  " requests successful · Oldest cached source · " +
                  freshness(oldest)}{" "}
              · {utc(feed.created)}
            </summary>
            {sources.map(([name, s]) => (
              <p key={name}>
                <b>{name}</b> · {s.status} · {utc(s.retrieved)} ·{" "}
                {freshness(s.retrieved)}{" "}
                {s.status !== "ok" &&
                  " · Previous values retained where available"}
              </p>
            ))}
            {data.snapshots.map((s) => (
              <Raw
                key={s.hash}
                name={s.origin + " · " + utc(s.created)}
                value={s}
              />
            ))}
          </details>
          <div className="chainBar tabs">
            {["Advisories", "Changes", "Alerts"].map((t) => (
              <button
                key={t}
                aria-pressed={t === tab}
                onClick={() => select(t)}
              >
                {t}
              </button>
            ))}
          </div>
          <Table
            key={series + tab}
            rows={rows}
            inspect={pick}
            columns={columns(
              tab === "Advisories"
                ? {
                    id: "Advisory",
                    purl: "Package",
                    score: "CVSS",
                    probability: "EPSS",
                    membership: "KEV",
                    modifiedAt: "OSV modified",
                  }
                : {
                    advisory: "Advisory",
                    category: "Change",
                    provider: "Source",
                    related: "Records",
                    review: "Review",
                    when: "Recorded",
                  },
            )}
            options={
              tab === "Advisories"
                ? {
                    purl: option("purl", "Package"),
                    membership: option("membership", "KEV"),
                  }
                : {
                    category: option("category", "Change"),
                    review: option("review", "Review"),
                  }
            }
          />
          <p>
            KEV and EPSS provide public context. Neither establishes compromise
            of a fictional service.
          </p>
          {row && (
            <Detail
              row={row}
              data={data}
              close={() => pick(null)}
              post={post}
              busy={busy}
              replay={replay}
            />
          )}
        </>
      )}
    </>
  );
}
