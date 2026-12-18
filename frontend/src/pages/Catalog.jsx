import React, { useState } from "react";
import {
  Globe,
  Braces,
  FileQuestion,
  Layers,
  FileCheck,
  RefreshCw,
  Eye,
  TriangleAlert,
} from "lucide-react";
import { useResource } from "../hooks/useResource";
import { processInventory } from "../services/api";
import { Table } from "../components/Table";
import { Modal, State } from "../components/Common";
import { Environment, Fields, Original } from "../components/Details";
import { Assistance } from "../components/Assistance";
import { label, utc } from "../utils/data";

const column = (accessorKey, header, cell) => ({
  accessorKey,
  header,
  ...(cell ? { cell } : {}),
});
const env = column("env", "Environment");
const status = column("status", "Documentation", ({ getValue }) => (
  <span
    className={
      "badge " +
      (getValue() === "Observed only"
        ? "Untracked"
        : getValue() === "Matched"
          ? "Tracked"
          : "")
    }
  >
    {getValue()}
  </span>
));
const apiColumns = [
  column("operation", "Operation"),
  column("protocol", "Protocol"),
  column("name", "API"),
  env,
  status,
  column("authentication", "Declared auth"),
  column("review", "Review", ({ getValue }) => (
    <span className={getValue() === "—" ? "" : "reviewFlag"}>{getValue()}</span>
  )),
];
const siteColumns = [
  column("name", "Website"),
  env,
  column("hostname", "Hostname"),
  column("service", "Business service"),
  column("doc", "Documentation"),
  column("observation", "Exposure", ({ row }) => (
    <span
      className={row.original.nonproduction_exposure ? "badge Untracked" : ""}
    >
      {row.original.observation}
    </span>
  )),
];
function Summary({ sites, data }) {
  const stats = sites
    ? [
        ["Websites", data.length, Globe],
        ["Documented", data.filter((x) => x.documented).length, FileCheck],
        [
          "Observed external",
          data.filter((x) => x.exposure === "external").length,
          Eye,
        ],
        [
          "External non-production",
          data.filter((x) => x.nonproduction_exposure).length,
          TriangleAlert,
        ],
      ]
    : [
        ["APIs", new Set(data.map((x) => x.api_id)).size, Braces],
        ["Operations", data.length, Layers],
        [
          "Matched",
          data.filter((x) => x.status === "Matched").length,
          FileCheck,
        ],
        [
          "Potentially undocumented",
          data.filter((x) => x.status === "Observed only").length,
          FileQuestion,
        ],
      ];
  return (
    <div className="metrics panel">
      {stats.map(([name, value, Icon]) => (
        <div key={name}>
          <Icon />
          <div>
            {name}
            <strong>{value}</strong>
          </div>
        </div>
      ))}
    </div>
  );
}
function Inspector({ row: r, sites, close }) {
  const records = useResource("/evidence?asset_id=" + r.asset_id);
  const decision = useResource("/inventory/environments/" + r.asset_id);
  const ids = sites ? r.evidence : r.observations.map((o) => o.evidence);
  return (
    <Modal
      drawer
      title={sites ? "Website details" : "API operation details"}
      close={close}
    >
      <h2>{r.name}</h2>
      <Assistance key={r.asset_id} kind="environment" id={r.asset_id} />
      <Fields
        items={{
          Asset: r.hostname,
          Environment: r.env,
          Data: "Synthetic",
          ...(sites
            ? {
                "Business service": r.service,
                Documentation: r.doc,
                "Observed exposure": r.observation,
                Source: r.source,
                "First seen": utc(r.first_seen),
                "Last seen": utc(r.last_seen),
              }
            : {
                Protocol: r.protocol,
                "Base URL": r.base_url,
                Operation: r.operation,
                Documentation: r.status,
                "Declared auth": r.authentication,
                "Runtime auth": r.runtime,
                Review: r.issues.join(" · ") || "None",
              }),
        }}
      />
      {!sites && (
        <>
          <h2>Source comparison</h2>
          <p>Metadata only. Runtime access has not been tested.</p>
          {r.observations.map((o) => (
            <Fields
              key={o.evidence}
              items={{
                Source: o.source,
                Version: o.version,
                Authentication: o.auth ?? "Not documented",
                Scope: o.scope,
                Observed: utc(o.at),
                Provenance: o.provenance,
              }}
            />
          ))}
        </>
      )}
      {sites &&
        (decision.data ? (
          <Environment decision={decision.data} />
        ) : (
          <State loading error={decision.error} />
        ))}
      <h2>Supporting evidence</h2>
      {records.data ? (
        records.data
          .filter((e) => ids.includes(e.id))
          .map((e) => <Original key={e.id} record={e} />)
      ) : (
        <State loading error={records.error} />
      )}
    </Modal>
  );
}
export default function Catalog({ sites, version, refresh }) {
  const { data, error } = useResource(
    sites ? "/inventory/websites" : "/inventory/operations",
    version,
  );
  const [selected, select] = useState(null),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  async function process() {
    setBusy(true);
    try {
      const result = await processInventory();
      setMessage(
        label(result.status) +
          " · " +
          result.added +
          " new records · " +
          result.duplicates +
          " duplicates · " +
          result.errors.length +
          " errors",
      );
      refresh();
    } catch (error) {
      setMessage(error.message || "Import unavailable. Check the local service and retry.");
    } finally {
      setBusy(false);
    }
  }
  const rows = (data || []).map((r) => ({
    ...r,
    env: label(r.environment),
    ...(sites
      ? {
          doc:
            r.documented == null
              ? "Unknown"
              : r.documented
                ? "Documented"
                : "Undocumented",
          observation:
            r.exposure === "external" ? "External" : label(r.exposure),
        }
      : {
          review:
            r.issues.length > 1 ? "Multiple differences" : r.issues[0] || "—",
        }),
  }));
  const options = (key, title) => [
    title,
    [...new Set(rows.map((r) => r[key]))].sort(),
  ];
  return (
    <>
      <section className="panel sectionTitle discovery">
        <span className="badge">Synthetic</span>
        <strong role="status">
          {busy ? "Processing…" : message || "Local service catalogue"}
        </strong>
        <button className="primary" disabled={busy} onClick={process}>
          <RefreshCw />
          Process inventory
        </button>
      </section>
      {!data ? (
        <State error={error} loading retry={refresh} />
      ) : !rows.length ? (
        <State>Process the local inventory to view records.</State>
      ) : (
        <>
          <Summary sites={sites} data={rows} />
          <Table
            rows={rows}
            columns={sites ? siteColumns : apiColumns}
            inspect={select}
            options={
              sites
                ? {
                    env: options("env", "Environment"),
                    doc: options("doc", "Documentation"),
                    observation: options("observation", "Exposure"),
                  }
                : {
                    protocol: options("protocol", "Protocol"),
                    env: options("env", "Environment"),
                    status: options("status", "Documentation"),
                    authentication: options("authentication", "Authentication"),
                  }
            }
          />
          <p className="note">
            {sites
              ? "Exposure comes from the website export. Orange marks external non-production observations."
              : "Observed-only operations require inventory review. Authentication declarations do not establish runtime access."}
          </p>
        </>
      )}
      {selected && (
        <Inspector row={selected} close={() => select(null)} sites={sites} />
      )}
    </>
  );
}
