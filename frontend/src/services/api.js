const base = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
export async function startDiscovery() {
  const res = await fetch(base + "/discovery/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ fixture: "violet-v1" }),
    signal: AbortSignal.timeout(30000),
  });
  if (!res.ok) throw Error("Import unavailable");
  return res.json();
}
async function get(path, signal) {
  const res = await fetch(base + path, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
  });
  if (!res.ok) throw Error("Request failed");
  return res.json();
}
export async function load(path, signal) {
  if (!path.startsWith("/evidence")) return get(path, signal);
  const records = [];
  for (;;) {
    const params = new URLSearchParams(path.split("?")[1]);
    params.set("limit", 500);
    params.set("offset", records.length);
    const page = await get("/evidence?" + params, signal);
    records.push(...page);
    if (page.length < 500) return records;
  }
}
