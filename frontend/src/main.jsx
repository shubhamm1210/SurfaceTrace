import React, { lazy, Suspense, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import "@fontsource-variable/inter/index.css";
import "./style.css";
import Shell, { groups, implemented } from "./layouts/Shell";
import { PageHeader, State } from "./components/Common";
import { useResource } from "./hooks/useResource";
import "./pages/supply.css";
import "./pages/priorities.css";
import "./pages/monitoring.css";
import "./console.css";
const Overview = lazy(() => import("./pages/Overview"));
const Inventory = lazy(() => import("./pages/Inventory"));
const Discovery = lazy(() => import("./pages/Discovery"));
const Catalog = lazy(() => import("./pages/Catalog"));
const Intelligence = lazy(() => import("./pages/Intelligence"));
const Supply = lazy(() => import("./pages/Supply"));
const Threats = lazy(() => import("./pages/Threats"));
const Priorities = lazy(() => import("./pages/Priorities"));
const Monitoring = lazy(() => import("./pages/Monitoring"));
const Relationships = lazy(() =>
  import("./pages/Monitoring").then((m) => ({ default: m.Relationships })),
);
function Content({ path, version, refresh }) {
  const assets = useResource("/assets", version);
  if (path === "/assets")
    return assets.data ? (
      <Inventory rows={assets.data} />
    ) : (
      <State error={assets.error} loading retry={refresh} />
    );
  return (
    <WithEvidence
      assets={assets}
      path={path}
      version={version}
      refresh={refresh}
    />
  );
}
function WithEvidence({ assets, path, version, refresh }) {
  const records = useResource("/evidence", version);
  if (!assets.data || !records.data)
    return (
      <State error={assets.error || records.error} loading retry={refresh} />
    );
  const Page = path === "/" ? Overview : Inventory;
  return <Page version={version} rows={assets.data} records={records.data} />;
}
const descriptions = {
  "/monitoring":
    "Compare saved observations, review changes and manage the local schedule.",
  "/graph":
    "Inspect fictional relationships and public advisory links. Paths do not establish exploitation.",
  "/priorities":
    "Review fictional findings against public advisories and declared service importance.",
  "/threats":
    "Compare public advisory snapshots and review links to fictional inventory.",
  "/vendors":
    "Review fictional service dependencies and their links to public advisories.",
  "/technologies":
    "Declared software and supporting evidence from the fictional workspace.",
  "/vulnerabilities":
    "Review fictional application evidence against a public advisory. No live testing.",
  "/apis": "Compare documented operations with the synthetic gateway export.",
  "/websites": "Review service environments and recorded exposure separately.",
  "/": "Asset coverage and original observations across the workspace.",
  "/assets": "Inspect assets, ownership and tracking status.",
  "/infrastructure": "Identities found in controlled synthetic observations.",
  "/discovery": "Processing history for the local synthetic catalogue.",
  "/evidence": "Inspect original observations and their source provenance.",
};
function App() {
  const [version, set] = useState(0);
  const refresh = () => set((v) => v + 1);
  return (
    <Shell version={version}>
      <Suspense fallback={<State loading />}>
        <Routes>
          {groups.flatMap(([, items]) =>
            items.map(([name, path]) => (
              <Route
                key={path}
                path={path}
                element={
                  implemented.includes(path) ? (
                    <>
                      <PageHeader
                        title={name}
                        subtitle={descriptions[path]}
                        refresh={refresh}
                      />
                      {path === "/monitoring" ? (
                        <Monitoring refresh={refresh} version={version} />
                      ) : path === "/graph" ? (
                        <Relationships version={version} />
                      ) : path === "/priorities" ? (
                        <Priorities version={version} refresh={refresh} />
                      ) : path === "/threats" ? (
                        <Threats version={version} refresh={refresh} />
                      ) : path === "/vendors" ? (
                        <Supply version={version} refresh={refresh} />
                      ) : ["/technologies", "/vulnerabilities"].includes(
                          path,
                        ) ? (
                        <Intelligence
                          key={path}
                          software={path === "/technologies"}
                          version={version}
                          refresh={refresh}
                        />
                      ) : ["/websites", "/apis"].includes(path) ? (
                        <Catalog
                          key={path}
                          sites={path === "/websites"}
                          version={version}
                          refresh={refresh}
                        />
                      ) : ["/infrastructure", "/discovery"].includes(path) ? (
                        <Discovery
                          key={path}
                          history={path === "/discovery"}
                          version={version}
                          refresh={refresh}
                        />
                      ) : (
                        <Content
                          key={path}
                          path={path}
                          version={version}
                          refresh={refresh}
                        />
                      )}
                    </>
                  ) : (
                    <PageHeader
                      title={name}
                      subtitle="Not implemented in Phase 3."
                    />
                  )
                }
              />
            )),
          )}
          <Route path="*" element={<State>Page not found.</State>} />
        </Routes>
      </Suspense>
    </Shell>
  );
}
createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
