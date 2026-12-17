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
const assets = [
  col("hostname", "Hostname"),
  col("env", "Environment"),
  col("relation", "Ownership"),
  col("tracking", "Tracking", badge),
  col("assessment", "Active assessment", () => (
    <span className="denied">
      <ShieldOff />
      Denied
    </span>
  )),
  kind,
];
const evidence = [
  col("hostname", "Asset"),
  col("source", "Source"),
  col("evidence_type", "Type"),
  col("provenance", "Provenance"),
  col("time", "Observed"),
  kind,
];
export default function Inventory({ rows, records }) {
  const [selected, select] = useState(null);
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
      }))
    : records.map((r) => ({
        ...r,
        hostname: names.get(r.asset_id) || r.asset_id,
        time: utc(r.observed_at),
        kind: dataKind(r),
      }));
  const values = (key) => [...new Set(data.map((r) => r[key]))].sort();
  return (
    <>
      {asset && <Metrics rows={rows} />}
      <Table
        rows={data}
        columns={asset ? assets : evidence}
        inspect={select}
        options={
          asset
            ? {
                env: ["Environment", values("env")],
                relation: ["Ownership", values("relation")],
                tracking: ["Tracking", values("tracking")],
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
