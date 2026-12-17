export const label = (s) =>
  ["uat", "qa"].includes(s)
    ? s.toUpperCase()
    : s.charAt(0).toUpperCase() + s.slice(1);
export const utc = (s) =>
  new Date(s).toISOString().slice(0, 19).replace("T", " ") + " UTC";
export const dataKind = (a) => (a.synthetic ? "Synthetic" : "Real");
export const tracking = (a) => (a.tracked ? "Tracked" : "Untracked");
export const count = (rows, key, value) =>
  rows.filter((a) => a[key] === value).length;
export function matches(row, query, filters) {
  return (
    Object.entries(filters).every(([key, v]) => !v || row[key] === v) &&
    Object.values(row).some(
      (v) =>
        typeof v === "string" &&
        v.toLowerCase().includes(query.trim().toLowerCase()),
    )
  );
}
