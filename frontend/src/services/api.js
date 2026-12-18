const base = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
export async function priorityPost(key, body) {
  const res = await fetch(base + "/priorities/" + key, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(30000),
  });
  if (res.status === 409) throw Error((await res.json()).detail);
  if (!res.ok) throw Error();
  return res.json();
}
export async function threatPost(path, body) {
  const res = await fetch(base + "/threats/" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(420000),
  });
  if (res.status === 409) throw Error((await res.json()).detail);
  if (!res.ok) throw Error();
  return res.json();
}
async function startRun(path, fixture) {
  const res = await fetch(base + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ fixture }),
    signal: AbortSignal.timeout(30000),
  });
  if (res.status === 409) throw Error((await res.json()).detail);
  if (!res.ok) throw Error();
  return res.json();
}
export const startDiscovery = () => startRun("/discovery/runs", "violet-v1");
export const processSupply = () => startRun("/supply/runs", "supply-v1");
export const compareInventory = () =>
  startRun("/intelligence/runs", "components-v1");
export const startReview = () =>
  startRun("/intelligence/runs", "software-lab-v1");
export const processInventory = () =>
  startRun("/inventory/runs", "services-v1");
async function get(path, signal) {
  const res = await fetch(base + path, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
  });
  if (!res.ok) throw Error("Request failed");
  return res.json();
}
export async function load(path, signal) {
  if (!path.startsWith("/evidence") && path !== "/inventory/operations")
    return get(path, signal);
  const records = [];
  for (;;) {
    const params = new URLSearchParams(path.split("?")[1]);
    params.set("limit", 500);
    params.set("offset", records.length);
    const page = await get(path.split("?")[0] + "?" + params, signal);
    records.push(...page);
    if (page.length < 500) return records;
  }
}
