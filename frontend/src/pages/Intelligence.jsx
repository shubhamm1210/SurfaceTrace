import React, { useState } from "react";
import { Link } from "react-router-dom";
import {
  Archive,
  ClipboardCheck,
  HelpCircle,
  FileSearch,
  Play,
  ExternalLink,
} from "lucide-react";
import { useResource } from "../hooks/useResource";
import { startReview, compareInventory } from "../services/api";
import { utc, label } from "../utils/data";
import { Fields } from "../components/Details";
import { Assistance, EvidenceSearch } from "../components/Assistance";
import { Modal, State } from "../components/Common";
import { Table } from "../components/Table";

const col = (accessorKey, header, cell) => ({
  accessorKey,
  header,
  ...(cell ? { cell } : {}),
});
const stateBadge = ({ getValue }) => (
  <span
    className={
      "badge " +
      ({
        Affected: "review-hit",
        Unaffected: "Tracked",
        "Potentially affected": "Untracked",
      }[getValue()] || "")
    }
  >
    {getValue()}
  </span>
);
const techCols = [
  col("host", "Asset"),
  col("product", "Technology"),
  col("release", "Version"),
  col("verification", "Evidence"),
  col("category", "Category"),
  col("origin", "Source"),
  col("candidateCount", "Candidates"),
];
const reviewCols = [
  col("host", "Asset"),
  col("state", "Applicability", stateBadge),
  col("product", "Technology"),
  col("release", "Version"),
  col("advisory", "Advisory"),
  col("severity", "CVSS"),
  col("probability", "EPSS"),
  col("listing", "KEV"),
];
const percent = (n) => (n == null ? "Unknown" : (n * 100).toFixed(2) + "%");
const listing = (k) =>
  k?.listed == null ? "Unknown" : k.listed ? "Listed" : "Not listed";
const providerNames = {
  nvd: "NVD",
  osv: "OSV",
  epss: "FIRST EPSS",
  kev: "CISA KEV",
  cpe: "NVD CPE",
};
function SourceStatus({ expanded, version }) {
  const result = useResource(
    expanded ? "/intelligence/catalogue" : "/intelligence/status",
    version,
  );
  if (!result.data)
    return (
      <p role="status">
        {result.error ? "Public cache unavailable" : "Checking local cache…"}
      </p>
    );
  if (expanded) {
    const { records, sources, created } = result.data;
    const stale = Date.now() - Date.parse(created) > 7 * 86400000;
    return (
      <details className="panel sourceStatus">
        <summary>
          Public catalogue · {records.length} advisories ·{" "}
          {new Set(records.map((r) => r.purl)).size} packages · {utc(created)}{" "}
          {stale ? " · Stale" : ""}
        </summary>
        {Object.entries(sources).map(([name, source]) => (
          <p key={name}>
            <b>{name.toUpperCase()}</b> · {source.status} ·{" "}
            {utc(source.retrieved)}
          </p>
        ))}
        <p>
          Historical OSV package releases with NVD, FIRST EPSS and CISA KEV
          metadata. All asset declarations are fictional.
        </p>
      </details>
    );
  }
  return (
    <details className="panel sourceStatus">
      <summary>
        Public advisory cache · Last sync attempt {utc(result.data.attempted)} ·{" "}
        {Object.values(result.data.providers).filter((v) => v.available).length}{" "}
        of {Object.keys(result.data.providers).length} cached
        {Object.values(result.data.providers).some(
          (v) => v.stale || v.error || !v.available,
        )
          ? " · Check source availability"
          : ""}
      </summary>
      {Object.entries(result.data.providers).map(([k, v]) => (
        <p key={k}>
          <b>{providerNames[k]}</b> ·{" "}
          {v.available ? utc(v.retrieved) : "Unavailable"}{" "}
          {v.stale ? " · Stale" : ""}
          {v.error ? " · Refresh failed" : ""}
        </p>
      ))}
      <p>
        Offline review uses a saved snapshot. Run the separate sync command to
        refresh public data, then repeat the local review.
      </p>
    </details>
  );
}
function Observation({ item: t }) {
  return (
    <section>
      <h2>Original observation · Synthetic</h2>
      <Fields
        items={{
          Asset: t.host,
          Source: t.source,
          Observed: utc(t.observed),
          Provenance: t.provenance,
          "Evidence ID": t.evidence_id,
        }}
      />
      <pre>{JSON.stringify(t.original, null, 2)}</pre>
    </section>
  );
}
function Inspector({ row: r, software, close }) {
  const t = software ? r : r.evidence[0];
  const { nvd, osv, epss, kev } = r.public || {};
  return (
    <Modal
      drawer
      close={close}
      title={software ? "Technology details" : "Applicability review"}
    >
      <h2>{r.host}</h2>
      <Assistance
        key={r.id}
        kind={software ? "technology" : "advisory"}
        id={r.id}
      />
      <p>Fictional asset · Local exercise</p>
      {!software && (
        <>
          <Fields
            items={{
              Advisory: r.advisory,
              Applicability: r.state,
              Decided: utc(r.decided),
              Method: r.method,
            }}
          />
          <h2>Decision evidence</h2>
          <p>{r.reason}</p>
          <Fields
            items={{
              Matched: r.matched.join(" · "),
              Missing: r.missing.join(" · ") || "None recorded",
              Conflicts: r.conflicts.join(" · ") || "None recorded",
            }}
          />
        </>
      )}
      <div className="related">
        <Link to={"/evidence?q=" + r.host}>Asset evidence</Link>
        {software && t.relationships?.length > 0 && (
          <Link
            to={
              "/vulnerabilities?q=" +
              r.host +
              "&product=" +
              encodeURIComponent(r.product)
            }
          >
            Review advisories
          </Link>
        )}
        {!software && (
          <Link to={"/priorities?q=" + r.advisory}>Risk findings</Link>
        )}
      </div>
      <h2>Normalised identity</h2>
      <Fields
        items={{
          Product: t.product,
          Vendor: t.vendor || "Unknown",
          Category: t.category,
          "Package URL": t.purl || "Unmapped",
          Version: r.release,
          Distribution: t.distribution || "Not supplied",
          Verification:
            r.release === "Conflicting" ? "Review required" : t.verification,
          Confidence: t.confidence,
          Gaps: t.gaps.join(" · ") || "None recorded",
          Candidates: t.relationships?.join(", ") || "None",
        }}
      />
      {!software && (
        <>
          <h2>Public advisory</h2>
          <Fields
            items={{
              Aliases: r.aliases.join(", ") || "Unavailable",
              "NVD status": nvd?.status || "Unavailable",
              Snapshot: r.snapshot_id,
              Severity: r.severity,
              "CVSS vector": nvd?.cvss?.vector || "Unknown",
              "CVSS source": nvd?.cvss?.source || "Unknown",
              "EPSS · 30 days": r.probability,
              Percentile: percent(epss?.percentile),
              "Score date": epss?.date || "Unavailable",
              KEV: r.listing,
              Catalogue: kev?.catalogue || "Unavailable",
              "Published fix": r.fixed || "Review required",
              ...(r.public.retrieved
                ? { "OSV retrieved": utc(r.public.retrieved) }
                : {}),
            }}
          />
          <h2>Remediation guidance</h2>
          <p>{r.remediation}</p>
          <div className="publicLinks">
            <a
              href={"https://nvd.nist.gov/vuln/detail/" + r.advisory}
              target="_blank"
              rel="noreferrer"
            >
              NVD <ExternalLink />
            </a>
            {r.aliases.map((a) => (
              <a
                key={a}
                href={"https://osv.dev/vulnerability/" + a}
                target="_blank"
                rel="noreferrer"
              >
                OSV <ExternalLink />
              </a>
            ))}
            {osv?.supplier ===
              "https://github.com/psf/requests/security/advisories/GHSA-9wx4-h78v-vm56" && (
              <a href={osv.supplier} target="_blank" rel="noreferrer">
                Supplier guidance <ExternalLink />
              </a>
            )}
          </div>
        </>
      )}
      {(software ? [r] : r.evidence).map((e) => (
        <Observation key={e.id} item={e} />
      ))}
    </Modal>
  );
}
function ReviewMetrics({ data }) {
  const items = [
    ["Decisions", data.length, FileSearch],
    [
      "Affected",
      data.filter((x) => x.state === "Affected").length,
      ClipboardCheck,
    ],
    [
      "Unaffected",
      data.filter((x) => x.state === "Unaffected").length,
      Archive,
    ],
    [
      "Uncertain",
      data.filter((x) => !["Affected", "Unaffected"].includes(x.state)).length,
      HelpCircle,
    ],
  ];
  return (
    <section className="panel metrics">
      {items.map(([name, n, Icon]) => (
        <div key={name}>
          <Icon />
          <div>
            {name}
            <strong>{n}</strong>
          </div>
        </div>
      ))}
    </section>
  );
}
export default function Intelligence({ software, version, refresh }) {
  const { data, error } = useResource(
    "/intelligence/" + (software ? "technologies" : "vulnerabilities"),
    version,
  );
  const expanded = Boolean(
    data?.some((r) =>
      software
        ? r.provenance.startsWith("components.jsonl:")
        : r.public.retrieved,
    ),
  );
  const [selected, select] = useState(null),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  async function run(compare) {
    setBusy(true);
    try {
      const result = await (compare ? compareInventory() : startReview());
      setMessage(
        result.errors.length
          ? result.errors.join(" · ")
          : compare
            ? "Inventory comparison complete"
            : "Local review complete",
      );
      refresh();
    } catch (error) {
      setMessage(
        error.message ||
          "Unable to review. Check the seed data and cached snapshot.",
      );
    } finally {
      setBusy(false);
    }
  }
  const rows = (data || [])
    .map((r) => {
      if (software)
        return {
          ...r,
          release: r.version || "Unknown",
          candidateCount: r.relationships.length,
          ecosystem: r.purl?.split("/")[0].slice(4) ?? "Unknown",
          related: r.relationships.join(" "),
          origin: ["lab-os", "lab-http"].includes(r.source)
            ? r.source.slice(4).toUpperCase()
            : label(r.source.replace("lab-", "")),
        };
      const cvss = r.public.nvd?.cvss,
        versions = new Set(r.evidence.map((t) => t.version).filter(Boolean));
      return {
        ...r,
        host: r.evidence[0].host,
        product: r.evidence[0].product,
        aliasesText: r.aliases.join(" "),
        sourceType: r.evidence[0].source.replace("lab-", ""),
        release:
          versions.size > 1 ? "Conflicting" : [...versions][0] || "Unknown",
        severity: cvss
          ? cvss.score + " " + label(cvss.severity.toLowerCase())
          : "Unknown",
        probability: percent(r.public.epss?.probability),
        listing: listing(r.public.kev),
      };
    })
    .sort((a, b) => a.host.localeCompare(b.host));
  const filter = (key, name) => [
    name,
    [...new Set(rows.map((x) => x[key]))].sort(),
  ];
  return (
    <>
      <section className="panel sectionTitle discovery">
        <span className="badge">Synthetic assets</span>
        <strong>{expanded ? "Package comparison" : "Offline review"}</strong>
        <Link to={software ? "/vulnerabilities" : "/technologies"}>
          {software ? "Vulnerabilities" : "Technology inventory"}
        </Link>
        <button disabled={busy} onClick={() => run(false)}>
          Run local review
        </button>
        <button className="primary" disabled={busy} onClick={() => run(true)}>
          <Play />
          {busy ? "Processing…" : "Compare inventory"}
        </button>
      </section>
      {message && <p role="status">{message}</p>}
      <EvidenceSearch />
      <SourceStatus
        key={String(expanded)}
        version={version}
        expanded={expanded}
      />
      {!data ? (
        <State error={error} loading retry={refresh} />
      ) : !data.length ? (
        <State>Run the local review to process the bundled observations.</State>
      ) : (
        <>
          {!software && <ReviewMetrics data={data} />}
          <Table
            key={String(expanded)}
            rows={rows}
            columns={software ? techCols : reviewCols}
            inspect={select}
            options={
              software
                ? {
                    category: filter("category", "Category"),
                    verification: filter("verification", "Verification"),
                    origin: filter("origin", "Source"),
                    ecosystem: filter("ecosystem", "Ecosystem"),
                  }
                : {
                    state: filter("state", "Applicability"),
                    product: filter("product", "Technology"),
                    severity: filter("severity", "Severity"),
                    sourceType: filter("sourceType", "Source"),
                  }
            }
          />
          <p className="note">
            {software
              ? "Inventory declarations are synthetic. Unknown versions are retained."
              : "Applicability is not evidence of compromise. CVSS describes severity, EPSS estimates 30-day exploitation likelihood and KEV records known exploitation."}
          </p>
        </>
      )}
      {selected && (
        <Inspector
          row={selected}
          software={software}
          close={() => select(null)}
        />
      )}
    </>
  );
}
