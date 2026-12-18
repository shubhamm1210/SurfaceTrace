import React, { useState, useEffect, useRef } from "react";
const LazyGraph = React.lazy(() =>
  import("cytoscape").then(({ default: cytoscape }) => ({
    default: (props) => <Canvas {...props} cytoscape={cytoscape} />,
  })),
);
import { Link } from "react-router-dom";
import { Table } from "../components/Table";
import { Modal, State } from "../components/Common";
import { Fields } from "../components/Details";
import { useResource } from "../hooks/useResource";
import { processSupply } from "../services/api";
import { utc } from "../utils/data";
import "./supply.css";
import { Assistance } from "../components/Assistance";

const colors = {
  Organisation: "#413676",
  Service: "#6442c1",
  Asset: "#265ba2",
  Provider: "#107768",
  Component: "#475973",
  Advisory: "#9d451b",
  Missing: "#757785",
  Domain: "#524070",
  Infrastructure: "#576270",
  Website: "#286183",
  API: "#036f83",
  Decision: "#814264",
  Finding: "#984229",
};
const cols = (items) =>
  Object.entries(items).map(([accessorKey, header]) => ({
    accessorKey,
    header,
  }));
const distinct = (rows, key) => [...new Set(rows.map((x) => x[key]))].sort();
const name = (data, key) => data.nodes.find((n) => n.id === key)?.label || key;

function Evidence({ data, edge }) {
  return (
    <details className="chainProof">
      <summary>
        {name(data, edge.source)} → {name(data, edge.target)} · {edge.state}
      </summary>
      {edge.evidence.map((e) => (
        <div key={e.id}>
          <p>
            {e.source} · {utc(e.observed)}
          </p>
          <small>{e.id}</small>
          <pre>{JSON.stringify(e.record, null, 2)}</pre>
        </div>
      ))}
    </details>
  );
}

export function Graph(props) {
  if (!props.data.nodes.length)
    return (
      <State>Process the fictional inventory to inspect relationships.</State>
    );
  return (
    <React.Suspense fallback={<State loading />}>
      <LazyGraph {...props} />
    </React.Suspense>
  );
}
function Canvas({ data, path, focus, setFocus, cytoscape }) {
  const holder = useRef(),
    instance = useRef();
  const [query, search] = useState(""),
    [filter, change] = useState(""),
    [selected, select] = useState(focus);
  const matches = data.nodes.filter((n) =>
    (n.label + " " + n.kind + " " + n.id + " " + (n.identity || ""))
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  const active = data.nodes.find((n) => n.id === selected);
  const edges = data.edges.filter(
    (e) => !filter || e.state === filter || e.relation === filter,
  );
  const adjacent = edges.filter((e) => [e.source, e.target].includes(selected));
  const go = (id) => {
    setFocus(id);
    select(id);
    search("");
  };
  useEffect(() => {
    const ids = path.length ? path : [focus];
    const relevant = edges.filter((e) =>
      path.length
        ? ids.includes(e.source) && ids.includes(e.target)
        : [e.source, e.target].includes(focus),
    );
    const visible = new Set([
      ...ids,
      ...relevant.flatMap((e) => [e.source, e.target]),
    ]);
    const nodes = data.nodes.filter((n) => visible.has(n.id));
    const coords = new Map();
    if (path.length) {
      path.forEach((id, i) =>
        coords.set(id, { x: (i % 2 ? 1 : 0) * 145, y: i * 92 }),
      );
    } else {
      coords.set(focus, { x: 0, y: 0 });
      for (const sign of [-1, 1]) {
        const near = nodes.filter(
          (n) =>
            n.id !== focus &&
            (relevant.some((e) => e.source === n.id && e.target === focus)
              ? -1
              : 1) === sign,
        );
        near.forEach((n, i) =>
          coords.set(n.id, {
            x: sign * 200,
            y: (i - (near.length - 1) / 2) * 85,
          }),
        );
      }
    }
    const cy = cytoscape({
      container: holder.current,
      layout: { name: "preset", fit: true, padding: 42 },
      minZoom: 0.15,
      maxZoom: 2,
      wheelSensitivity: 0.22,
      elements: [
        ...nodes.map((n) => ({
          data: {
            id: n.id,
            label: n.label.replace(".vendor.example", ".vendor\n.example"),
            color: colors[n.kind],
          },
          position: coords.get(n.id),
        })),
        ...relevant.map((e) => ({
          data: { id: e.id, source: e.source, target: e.target },
          classes:
            (path.indexOf(e.source) >= 0 &&
            path.indexOf(e.target) === path.indexOf(e.source) + 1
              ? "route "
              : "") + e.state.split(" ")[0],
        })),
      ],
      style: [
        {
          selector: "node",
          style: {
            shape: "round-rectangle",
            width: 138,
            height: 46,
            "background-color": "data(color)",
            label: "data(label)",
            color: "white",
            "text-valign": "center",
            "text-wrap": "wrap",
            "text-max-width": 128,
            "font-size": 15,
            "font-family": "Inter Variable",
          },
        },
        {
          selector: "edge",
          style: {
            "curve-style": "bezier",
            "target-arrow-shape": "triangle",
            "line-color": "#96a6bc",
            "target-arrow-color": "#96a6bc",
            width: 2,
          },
        },
        {
          selector: ".route",
          style: {
            width: 4,
            "line-color": "#7140cb",
            "target-arrow-color": "#7140cb",
          },
        },
        { selector: ".Inferred", style: { "line-style": "dashed" } },
        { selector: ".Unknown", style: { "line-style": "dotted" } },
        {
          selector: "node:selected",
          style: { "border-width": 4, "border-color": "#f0aa42" },
        },
      ],
    });
    instance.current = cy;
    cy.getElementById(focus).select();
    cy.on("tap", "node", (e) => select(e.target.id()));
    const fit = () => {
      cy.resize();
      cy.fit(undefined, 42);
    };
    const observer = new ResizeObserver(fit);
    observer.observe(holder.current);
    return () => {
      observer.disconnect();
      cy.destroy();
    };
  }, [data, path, focus, filter]);
  return (
    <section className="panel chainGraph">
      <div className="chainBar">
        <input
          type="search"
          aria-label="Search nodes"
          placeholder="Find a node"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label="Focus node"
          value={focus}
          onChange={(e) => go(e.target.value)}
        >
          {!matches.some((n) => n.id === focus) && (
            <option value={focus}>Choose match</option>
          )}
          {matches.map((n) => (
            <option key={n.id} value={n.id}>
              {n.label} · {n.id}
            </option>
          ))}
        </select>
        <select
          aria-label="Relationship"
          value={filter}
          onChange={(e) => change(e.target.value)}
        >
          <option value="">All relationships</option>
          {[...new Set(data.edges.flatMap((e) => [e.state, e.relation]))]
            .sort()
            .map((f) => (
              <option key={f}>{f}</option>
            ))}
        </select>
        <button onClick={() => instance.current.fit(undefined, 42)}>Fit</button>
        <button
          onClick={() => {
            change("");
            go(
              data.nodes.find((n) => n.id === "checkout")?.id ||
                data.nodes[0].id,
            );
            instance.current.fit(undefined, 42);
          }}
        >
          Reset
        </button>
        {path.length > 0 && (
          <button onClick={() => go(selected)}>Exit path</button>
        )}
      </div>
      {query && (
        <div className="chainBar">
          {matches.length
            ? matches.slice(0, 5).map((n) => (
                <button key={n.id} onClick={() => go(n.id)}>
                  {n.label}
                </button>
              ))
            : "No matching nodes"}
        </div>
      )}
      <div className="chainGrid">
        <div
          ref={holder}
          className="chainCanvas"
          aria-label="Dependency network"
        />
        <section>
          <span className="badge">{active.kind}</span>
          <h2>{active.label}</h2>
          <p>
            {active.synthetic ? "Fictional record" : "Genuine public advisory"}{" "}
            · {active.id}
          </p>
          {active.identity && (
            <p>
              {active.identity} · {active.version || "Unknown version"}
            </p>
          )}
          <p>
            {active.gaps?.join(" · ")} {active.alias}
          </p>
          <button onClick={() => go(selected)}>Focus connections</button>
          {active.kind === "Finding" && (
            <Link to={"/priorities?record=" + active.id.slice(5)}>
              Open risk record
            </Link>
          )}
          {active.kind === "Asset" && active.asset_id && (
            <Link to={"/assets?record=" + active.asset_id}>
              Open asset record
            </Link>
          )}
          <h3>Relationship evidence</h3>
          {adjacent.map((e) => (
            <Evidence key={e.id} data={data} edge={e} />
          ))}
          {!adjacent.length && <p>No matching links.</p>}
          {active.observation && (
            <details>
              <summary>Record evidence</summary>
              <pre>{JSON.stringify(active.observation, null, 2)}</pre>
            </details>
          )}
        </section>
      </div>
      <div className="chainBar">
        {Object.entries(colors)
          .filter(([k]) => data.nodes.some((n) => n.kind === k))
          .map(([k, v]) => (
            <span key={k}>
              <i style={{ background: v }} />
              {k}
            </span>
          ))}
      </div>
      <p>
        Drag to pan · Scroll to zoom · Dashed links are inferred, dotted links
        are unknown. Purple highlights the selected dependency path.
      </p>
    </section>
  );
}

function ComponentReview({ row }) {
  const { data } = useResource("/intelligence/vulnerabilities");
  const match = data?.find(
    (d) =>
      d.advisory === row.advisory &&
      d.state === row.applicability &&
      d.evidence.some((e) => e.original.id === row.component),
  );
  return match ? (
    <Assistance key={match.id} kind="advisory" id={match.id} />
  ) : (
    <p>
      Run Compare inventory in Vulnerabilities to enable optional local
      component review.
    </p>
  );
}

export default function Supply({ version, refresh }) {
  const { data, error } = useResource("/supply/graph", version);
  const [tab, setTab] = useState("Providers"),
    [row, pick] = useState(null),
    [msg, notify] = useState(""),
    [busy, wait] = useState(false);
  const [path, route] = useState([]),
    [focus, setFocus] = useState("web");
  async function run() {
    wait(true);
    try {
      await processSupply();
      refresh();
      notify("Supply chain processed");
    } catch (error) {
      notify(
        error.message || "Processing unavailable. Check the seeded workspace.",
      );
    } finally {
      wait(false);
    }
  }
  function show(key, trail = []) {
    pick(null);
    route(trail);
    setFocus(key);
    setTab("Graph");
  }
  if (error || !data)
    return <State loading={!error} error={error} retry={refresh} />;
  const providers = data.providers?.map((p) => ({
    ...p,
    serviceList: p.services.join(", ") || "No service recorded",
    date: utc(p.observed),
  }));
  const impacts = data.impacts?.map((i) => ({
    ...i,
    label: name(data, i.component),
  }));
  const paths =
    row &&
    data.dependencies?.filter(
      (p) =>
        p.root === row.id ||
        (p.target === row.id &&
          data.nodes.find((n) => n.id === p.root)?.kind === "Service"),
    );
  return (
    <>
      <section className="panel sectionTitle discovery">
        <span className="badge">Synthetic organisations</span>
        <strong>Supply chain</strong>
        <button className="primary" onClick={run} disabled={busy}>
          {busy ? "Processing…" : "Process supply chain"}
        </button>
      </section>
      {msg && <p role="status">{msg}</p>}
      {!providers ? (
        <State>
          Process the local inventory to review providers and service
          dependencies.
        </State>
      ) : (
        <>
          <div className="chainStats panel">
            {[
              ["Providers", providers.length],
              [
                "Shared providers",
                providers.filter((p) => p.concentration > 1).length,
              ],
              ["Graph nodes", data.nodes.length],
              ["Relationships", data.edges.length],
            ].map(([k, v]) => (
              <div key={k}>
                {k}
                <strong>{v}</strong>
              </div>
            ))}
          </div>
          <div className="chainBar tabs">
            {["Providers", "Impact", "Graph"].map((t) => (
              <button
                key={t}
                aria-pressed={tab === t}
                onClick={() => {
                  setTab(t);
                  route([]);
                }}
              >
                {t}
              </button>
            ))}
          </div>
          {tab === "Providers" && location.search.includes("focus=shared") && (
            <Link to="/vendors">
              Shared providers only · Show all providers
            </Link>
          )}
          {tab === "Providers" ? (
            <Table
              key="providers"
              rows={
                new URLSearchParams(location.search).get("focus") === "shared"
                  ? providers.filter((p) => p.concentration > 1)
                  : providers
              }
              inspect={pick}
              columns={cols({
                label: "Provider",
                category: "Category",
                verification: "Verification",
                concentration: "Services",
                serviceList: "Business services",
                date: "Observed",
              })}
              options={{
                category: ["Category", distinct(providers, "category")],
                verification: [
                  "Verification",
                  distinct(providers, "verification"),
                ],
              }}
            />
          ) : tab === "Impact" ? (
            <>
              <p>
                Service and advisory pairs for review. A component decision does
                not establish application exposure.
              </p>
              <Table
                key="impact"
                rows={impacts}
                inspect={pick}
                columns={cols({
                  service: "Service",
                  label: "Component",
                  advisory: "Public advisory",
                  applicability: "Applicability",
                  depth: "Depth",
                  status: "Review",
                })}
                options={{
                  status: ["Review status", distinct(impacts, "status")],
                  service: ["Service", distinct(impacts, "service")],
                }}
              />
            </>
          ) : (
            <Graph
              data={data}
              path={path}
              focus={focus}
              setFocus={(id) => {
                route([]);
                setFocus(id);
              }}
            />
          )}
          <p>
            Fictional services and assets · Genuine public advisories ·
            Dependencies grant no ownership or assessment permission.
          </p>
          {row && (
            <Modal
              drawer
              title={
                row.service
                  ? "Potential downstream impact"
                  : "Provider evidence"
              }
              close={() => pick(null)}
            >
              <h2>{row.service || row.label}</h2>
              {row.service ? (
                <>
                  <Fields
                    items={{
                      Component: row.label,
                      Advisory: row.advisory,
                      Applicability: row.applicability,
                      Review: row.status,
                      Depth: row.depth,
                      Uncertainty:
                        row.gaps.join(" · ") || "Runtime exposure unverified",
                    }}
                  />
                  <p>{row.reason}</p>
                  <p>{row.path.map((k) => name(data, k)).join(" → ")}</p>
                  <button onClick={() => show(row.path[0], row.path)}>
                    Highlight path
                  </button>
                  <ComponentReview row={row} />
                  {row.path.slice(1).map((k, i) => (
                    <Evidence
                      key={k}
                      data={data}
                      edge={data.edges.find(
                        (e) => e.source === row.path[i] && e.target === k,
                      )}
                    />
                  ))}{" "}
                </>
              ) : (
                <>
                  <Fields
                    items={{
                      Category: row.category,
                      Verification: row.verification,
                      Confidence: row.confidence,
                      Services: row.serviceList,
                      Observed: row.date,
                    }}
                  />
                  <button onClick={() => show(row.id)}>View connections</button>
                  <h2>Supporting records</h2>
                  {row.incoming.map((e) => (
                    <Evidence key={e.id} edge={e} data={data} />
                  ))}
                  <h2>Service and dependency paths</h2>
                  {paths.map((p) => (
                    <button
                      className="chainPath"
                      key={p.root + p.target}
                      onClick={() => show(p.root, p.path)}
                    >
                      {p.depth === 1 ? "Direct" : "Transitive"} ·{" "}
                      {p.path.map((k) => name(data, k)).join(" → ")}
                    </button>
                  ))}
                  <h2>Advisory links</h2>
                  {impacts
                    .filter((i) => i.path.includes(row.id))
                    .map((i) => (
                      <button
                        className="chainPath"
                        key={i.path.join()}
                        onClick={() => pick(i)}
                      >
                        {i.service} · {i.advisory} · {i.status}
                      </button>
                    ))}
                  {!impacts.some((i) => i.path.includes(row.id)) && (
                    <p>No selected impact path includes this provider.</p>
                  )}
                </>
              )}
            </Modal>
          )}
        </>
      )}
    </>
  );
}
