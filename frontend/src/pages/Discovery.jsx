import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Play, History, Server } from "lucide-react";
import { Modal, State } from "../components/Common";
import { Table } from "../components/Table";
import { useResource } from "../hooks/useResource";
import { startDiscovery } from "../services/api";
import { utc, label } from "../utils/data";
import Inventory from "./Inventory";

const columns = [
  ["started", "Started (UTC)"],
  ["outcome", "Outcome"],
  ["processed", "Rows"],
  ["new_assets", "New assets"],
  ["new_evidence", "New evidence"],
  ["duplicates", "Duplicates"],
  ["issues", "Errors"],
].map(([accessorKey, header]) => ({ accessorKey, header }));
function Run({ run, close }) {
  return (
    <Modal drawer title="Discovery run" close={close}>
      <h2>{label(run.status)} · Synthetic</h2>
      <dl>
        {Object.entries({
          "Run ID": run.id,
          Started: utc(run.created_at),
          Finished: run.finished_at ? utc(run.finished_at) : "In progress",
          Rows: run.processed,
          "New assets": run.new_assets,
          "New evidence": run.new_evidence,
          "Duplicate links": run.duplicates,
          "Evidence links": run.evidence_ids.length,
        }).map(([name, v]) => (
          <React.Fragment key={name}>
            <dt>{name}</dt>
            <dd>{v}</dd>
          </React.Fragment>
        ))}
      </dl>
      {run.status === "partial" && (
        <p className="notice">
          Valid observations were retained. Review the rejected input below
          before retrying.
        </p>
      )}
      <h2>Processing errors</h2>
      {run.errors.length ? (
        run.errors.map((e, i) => (
          <p key={i}>
            {e.line ? "Line " + e.line + " · " : ""}
            {e.message}
          </p>
        ))
      ) : (
        <p>No errors recorded.</p>
      )}
    </Modal>
  );
}
export default function Discovery({ history, version, refresh }) {
  const { data, error } = useResource(
    history ? "/discovery/runs" : "/assets?discovered=true",
    version,
  );
  const [busy, setBusy] = useState(false),
    [issue, setIssue] = useState(false),
    [selected, select] = useState(null);
  async function run() {
    setBusy(true);
    setIssue(false);
    try {
      const result = await startDiscovery();
      select(result);
      refresh();
    } catch (error) {
      setIssue(
        error.message ||
          "Unable to confirm the import. Check discovery history before retrying.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <section className="panel sectionTitle discovery">
        <span className="badge">Synthetic</span>
        <strong>Violet · Local observations</strong>
        {history ? (
          <Link to="/infrastructure">
            <Server />
            Infrastructure
          </Link>
        ) : (
          <>
            <Link to="/technologies">Technologies</Link>
            <Link to="/discovery">
              <History />
              Discovery history
            </Link>
          </>
        )}
        <button className="primary" disabled={busy} onClick={run}>
          <Play />
          {busy ? "Processing…" : "Run discovery"}
        </button>
      </section>
      {busy && <progress aria-label="Processing observations" />}
      {issue && <p role="alert">{issue}</p>}
      {!data ? (
        <State loading error={error} retry={refresh} />
      ) : !data.length ? (
        <State>
          No discovery records yet. Run the local catalogue to begin.
        </State>
      ) : history ? (
        <Table
          rows={data.map((r) => ({
            ...r,
            started: utc(r.created_at).slice(0, 19),
            outcome: label(r.status),
            issues: r.errors.length,
          }))}
          columns={columns}
          inspect={select}
        />
      ) : (
        <Inventory rows={data} discovered />
      )}
      {selected && <Run run={selected} close={() => select(null)} />}
    </>
  );
}
