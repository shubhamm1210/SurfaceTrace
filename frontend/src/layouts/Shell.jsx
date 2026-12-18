import React, { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  Layers,
  ListChecks,
  LayoutDashboard,
  Boxes,
  Braces,
  Globe,
  Server,
  Cpu,
  ShieldAlert,
  Handshake,
  Network,
  RadioTower,
  Activity,
  History,
  Files,
  PanelLeft,
  ChevronRight,
  Building2,
  Database,
  Plug,
  Menu,
  X,
} from "lucide-react";
import { useResource } from "../hooks/useResource";
import { Status } from "../components/Common";
export const groups = [
  [
    "Inventory",
    [
      ["Overview", "/", LayoutDashboard],
      ["Asset Inventory", "/assets", Boxes],
      ["Website Inventory", "/websites", Globe],
      ["API Inventory", "/apis", Braces],
      ["Infrastructure", "/infrastructure", Server],
      ["Technology Inventory", "/technologies", Cpu],
    ],
  ],
  [
    "Risk & intelligence",
    [
      ["Vulnerabilities", "/vulnerabilities", ShieldAlert],
      ["Third-Party Risks", "/vendors", Handshake],
      ["Attack Surface Graph", "/graph", Network],
      ["Threat Intelligence", "/threats", RadioTower],
      ["Risk Prioritisation", "/priorities", ListChecks],
    ],
  ],
  [
    "Operations",
    [
      ["Continuous Monitoring", "/monitoring", Activity],
      ["Discovery History", "/discovery", History],
      ["Evidence Explorer", "/evidence", Files],
    ],
  ],
];
export const implemented = [
  "/monitoring",
  "/graph",
  "/priorities",
  "/threats",
  "/vendors",
  "/technologies",
  "/vulnerabilities",
  "/websites",
  "/apis",
  "/",
  "/assets",
  "/evidence",
  "/infrastructure",
  "/discovery",
];
function Sidebar({ compact, toggle, close }) {
  return (
    <aside>
      <div className="brand">
        <Layers size={26} />
        <strong>
          Surface<span>Trace</span>
        </strong>
        <button className="mobile" aria-label="Close menu" onClick={close}>
          <X />
        </button>
      </div>
      <nav>
        {groups.map(([title, items]) => (
          <section key={title}>
            <h3>{title}</h3>
            {items.map(([name, path, Icon]) => (
              <NavLink
                key={path}
                to={path}
                title={
                  name +
                  (implemented.includes(path) ? "" : " · Not implemented")
                }
                aria-label={name}
                onClick={close}
              >
                <Icon />
                <span>{name}</span>
                {!implemented.includes(path) && <small>Later</small>}
              </NavLink>
            ))}
          </section>
        ))}
      </nav>
      <button
        className="collapse"
        aria-expanded={!compact}
        title={compact ? "Expand navigation" : "Collapse navigation"}
        aria-label="Toggle sidebar"
        onClick={toggle}
      >
        <PanelLeft />
        <span>Collapse sidebar</span>
      </button>
    </aside>
  );
}
function Breadcrumbs({ page }) {
  return (
    <div className="crumb">
      <span>{page[0]}</span>
      <ChevronRight />
      {page[1]}
    </div>
  );
}
export default function Shell({ children, version }) {
  const [compact, set] = useState(() => {
      const saved = localStorage.getItem("st.sidebar");
      return saved
        ? saved === "compact"
        : window.matchMedia("(min-width:901px) and (max-width:1100px)").matches;
    }),
    [open, show] = useState(false);
  const { pathname: path, search } = useLocation();
  const page = groups
    .flatMap(([g, items]) => items.map(([n, p]) => [g, n, p]))
    .find((x) => x[2] === path) || ["Workspace", "Page unavailable"];
  const api = useResource("/health", version),
    db = useResource("/health/db", version);
  return (
    <div
      className={"shell " + (compact ? "compact " : "") + (open ? "open" : "")}
    >
      {open && <div className="shade" onClick={() => show(false)} />}
      <Sidebar
        compact={compact}
        toggle={() => {
          localStorage.setItem("st.sidebar", compact ? "expanded" : "compact");
          set(!compact);
        }}
        close={() => show(false)}
      />
      <div className="workspace">
        <header>
          <button
            className="mobile"
            aria-label="Open menu"
            onClick={() => show(true)}
          >
            <Menu />
          </button>
          <Breadcrumbs page={page} />
          <div className="context">
            <Building2 />
            Synthetic Violet Bank
          </div>
          <Status icon={Plug} name="API" result={api} />
          <Status icon={Database} name="Database" result={db} />
        </header>
        <main data-page={path} key={path + search}>
          {children}
        </main>
      </div>
    </div>
  );
}
