import React from "react";
import { Assistance } from "./Assistance";
import { Modal, State } from "./Common";
import { utc, dataKind } from "../utils/data";
import { useResource } from "../hooks/useResource";
export function Fields({ items }) {
  return (
    <dl>
      {Object.entries(items).map(([k, v]) => (
        <React.Fragment key={k}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </React.Fragment>
      ))}
    </dl>
  );
}
export function Original({ record: r }) {
  const [copy, setCopy] = React.useState("Copy JSON");
  return (
    <section>
      <Fields
        items={{
          Source: r.source,
          "Evidence ID": r.id,
          Provenance: r.provenance,
          Type: r.evidence_type,
          Observed: utc(r.observed_at),
          Ingested: utc(r.created_at),
          Data: dataKind(r),
        }}
      />
      <div className="sourceHead">
        <h3>Original observation</h3>
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(
                JSON.stringify(r.observation, null, 2),
              );
              setCopy("Copied");
            } catch {
              setCopy("Select JSON below");
            }
          }}
        >
          {copy}
        </button>
      </div>
      <p>As recorded by the source, before inventory classification.</p>
      <pre>{JSON.stringify(r.observation, null, 2)}</pre>
    </section>
  );
}
function Associated({ id }) {
  const { data, error } = useResource("/evidence?asset_id=" + id);
  if (!data?.length)
    return (
      <State loading={!error && !data} error={error}>
        No associated evidence.
      </State>
    );
  return data.map((r) => <Original record={r} key={r.id} />);
}
export function Environment({ decision: d }) {
  if (!d) return null;
  return (
    <section>
      <h2>Environment rationale</h2>
      <p>{d.reason}</p>
      <Fields
        items={{
          Confidence: d.confidence,
          ...Object.fromEntries(
            Object.entries(d.signals).map(([key, values]) => [
              key.charAt(0).toUpperCase() + key.slice(1),
              values.join(", ") || "—",
            ]),
          ),
          Conflicts: d.conflicts.join(", ") || "None",
          Missing: d.missing.join(", ") || "None",
          "Evidence IDs": d.evidence.join(", ") || "No declarations",
        }}
      />
    </section>
  );
}
export function Details({ row: r, close, asset }) {
  return (
    <Modal
      drawer
      title={asset ? "Asset details" : "Evidence details"}
      close={close}
    >
      <h2>{r.hostname}</h2>
      {asset ? (
        <>
          <Fields
            items={{
              Environment: r.env,
              Ownership: r.relation,
              "Recorded owner": r.owner || "Unknown",
              Lifecycle: r.life,
              Tracking: r.tracking,
              "Active assessment": "Denied",
              Data: r.kind,
              "Asset ID": r.id,
            }}
          />
          <Assistance key={r.id} kind="ownership" id={r.id} />
          {r.attribution && (
            <>
              <h2>Attribution rationale</h2>
              <p>{r.attribution.reason}</p>
              <Fields
                items={{
                  Confidence: r.attribution.confidence,
                  Verification: r.attribution.verification,
                  Review: r.review,
                  "Missing / disputed": r.attribution.gaps.join(", ") || "None",
                  "First seen": utc(r.attribution.first_seen),
                  "Last seen": utc(r.attribution.last_seen),
                  Sources: r.sources,
                  "Supporting IDs":
                    r.attribution.supporting.join(", ") || "None",
                }}
              />
            </>
          )}
          <Environment decision={r.environment_result} />
          <Assistance key={"env" + r.id} kind="environment" id={r.id} />
          <h2>Associated evidence</h2>
          <Associated id={r.id} />
        </>
      ) : (
        <Original record={r} />
      )}
    </Modal>
  );
}
