import React, { useEffect, useRef } from "react";
import {
  Boxes,
  Building2,
  Handshake,
  EyeOff,
  RefreshCw,
  SearchX,
  LoaderCircle,
  AlertCircle,
  X,
} from "lucide-react";
import { count } from "../utils/data";
export function Status({ icon: Icon, name, result }) {
  const text = result.error
    ? "Unavailable"
    : result.data
      ? "Connected"
      : "Checking";
  return (
    <span className="status" title={name + " · " + text}>
      <Icon />
      {name}
      <i className={text} />
      <span>{text}</span>
    </span>
  );
}
export function PageHeader({ title, subtitle, refresh }) {
  return (
    <div className="heading">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {refresh && (
        <button onClick={refresh}>
          <RefreshCw />
          Refresh
        </button>
      )}
    </div>
  );
}
export function Metrics({ rows }) {
  const items = [
    ["Total assets", rows.length, Boxes],
    ["Owned", count(rows, "ownership", "owned"), Building2],
    ["Third-party", count(rows, "ownership", "third-party"), Handshake],
    ["Untracked", count(rows, "tracked", false), EyeOff],
  ];
  return (
    <div className="metrics panel">
      {items.map(([title, n, Icon]) => (
        <div key={title}>
          <Icon />
          <div>
            {title}
            <strong>{n}</strong>
          </div>
        </div>
      ))}
    </div>
  );
}
export function State({ error, loading, children, retry }) {
  const Icon = error ? AlertCircle : loading ? LoaderCircle : SearchX;
  return (
    <div className="state" role="status">
      <Icon />
      {error
        ? "Unable to load records."
        : loading
          ? "Loading records…"
          : children}
      {error && retry && <button onClick={retry}>Retry</button>}
    </div>
  );
}
export function Modal({ title, close, children, drawer = false }) {
  const ref = useRef();
  useEffect(() => {
    const el = ref.current;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={drawer ? "drawer" : ""}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div>
        <div className="modalTitle">
          <h2>{title}</h2>
          <button aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function Confirm({ title, close, confirm, children }) {
  return (
    <Modal title={title} close={close}>
      <p>{children}</p>
      <footer>
        <button onClick={close}>Cancel</button>
        <button className="primary" onClick={confirm}>
          Confirm
        </button>
      </footer>
    </Modal>
  );
}
