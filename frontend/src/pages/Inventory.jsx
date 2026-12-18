import React, { useState } from "react";
import { ShieldOff } from "lucide-react";
import { Metrics } from "../components/Common";
import { Table } from "../components/Table";
import { Details } from "../components/Details";
import { dataKind, label, tracking, utc } from "../utils/data";
const col = (accessorKey, header, cell) => ({
  accessorKey,
  header,
  ...(cell ? { cell } : {}),
});
const badge = ({ getValue }) => (
  <span className={"badge " + getValue()}>{getValue()}</span>
);
const kind = col("kind", "Data", badge);
const review = col("review", "Review", ({ getValue }) =>
  getValue() === "—" ? (
    "—"
  ) : (
    <span className="badge Untracked">{getValue()}</span>
  ),
);
const infrastructure = [
  col("hostname", "Identity"),
  review,
  col("relation", "Ownership"),
  col("tracking", "Tracking", badge),
  col("first", "First seen"),
  col("last", "Last seen"),
  col("sources", "Sources"),
];
const assets = [
  col("hostname", "Hostname"),
  col("env", "Environment"),
  col("relation", "Ownership"),
  col("tracking", "Tracking", badge),
  review,
  col("life", "Lifecycle"),
  col("assessment", "Active assessment", () => (
    <span className="denied">
      <ShieldOff />
      Denied
    </span>
  )),
];
const evidence = [
  col("hostname", "Asset"),
  col("source", "Source"),
  col("evidence_type", "Type"),
  col("provenance", "Provenance", ({ getValue }) => {
    const value = getValue();
    return (
      <span title={value}>
        {value.length > 35 ? value.slice(0, 29) + "…" : value}
      </span>
    );
  }),
  col("time", "Observed"),
  kind,
];
export default function Inventory({ rows, records, discovered = false }) {
  const [selection, select] = useState(undefined);
  const asset = !records;
  const names = new Map(rows.map((a) => [a.id, a.hostname]));
  const data = asset
    ? rows.map((a) => ({
        ...a,
        env: label(a.environment),
        relation: label(a.ownership),
        life: label(a.lifecycle),
        tracking: tracking(a),
        assessment: "Denied",
        kind: dataKind(a),
        review: a.attribution?.shadow
          ? "Possible shadow"
          : a.attribution?.confidence === "conflicting"
            ? "Conflict"
            : "—",
        first: a.attribution && utc(a.attribution.first_seen).slice(0, 10),
        last: a.attribution && utc(a.attribution.last_seen).slice(0, 10),
        sources: a.attribution?.sources.join(", "),
      }))
    : records.map((r) => ({
        ...r,
        hostname: names.get(r.asset_id) || r.asset_id,
        time: utc(r.observed_at),
        kind: dataKind(r),
      }));
  const values = (key) => [...new Set(data.map((r) => r[key]))].sort();
  const selected =
    selection === undefined && asset
      ? data.find(
          (r) => r.id === new URLSearchParams(location.search).get("record"),
        )
      : selection;
  return (
    <>
      {asset && <Metrics rows={rows} />}
      <Table
        rows={data}
        columns={discovered ? infrastructure : asset ? assets : evidence}
        inspect={select}
        options={
          asset
            ? {
                env: ["Environment", values("env")],
                relation: ["Ownership", values("relation")],
                tracking: ["Tracking", values("tracking")],
                review: ["Review", values("review")],
              }
            : {
                source: ["Source", values("source")],
                evidence_type: ["Type", values("evidence_type")],
              }
        }
      />
      {selected && (
        <Details row={selected} asset={asset} close={() => select(null)} />
      )}
    </>
  );
}
