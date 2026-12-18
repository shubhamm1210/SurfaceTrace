import React, { useState, useMemo } from "react";
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getPaginationRowModel,
  flexRender,
} from "@tanstack/react-table";
import {
  Search,
  ChevronLeft,
  ChevronRight,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
} from "lucide-react";
import { matches } from "../utils/data";
import { useLocation } from "react-router-dom";
import { State } from "./Common";
const signals = new Set([
  "env",
  "relation",
  "status",
  "verification",
  "outcome",
  "band",
  "protocol",
  "listing",
  "origin",
  "observation",
]);
function Cell({ cell }) {
  const value = cell.getValue();
  const content = flexRender(cell.column.columnDef.cell, cell.getContext());
  if (
    !signals.has(cell.column.id) ||
    typeof value !== "string" ||
    value.length > 28
  )
    return content;
  const tone =
    /conflict|critical|failed|^Listed$|^High$|^External$|untracked/i.test(value)
      ? "attention"
      : /unknown|partial|review required|potential|replay|stale/i.test(value)
        ? "watch"
        : /completed|^production$|^owned$|resolved|internal|declared/i.test(
              value,
            )
          ? "good"
          : "standard";
  return <span className={"signal " + tone}>{content}</span>;
}
function Filters({ query, search, options, filters, filter, clear }) {
  return (
    <div className="filters">
      <label>
        <Search />
        <input
          type="search"
          placeholder="Search records…"
          aria-label="Search records"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
      </label>
      {Object.entries(options).map(([key, [name, values]]) => (
        <select
          key={key}
          aria-label={name}
          value={filters[key] || ""}
          onChange={(e) => filter({ ...filters, [key]: e.target.value })}
        >
          <option value="">{name}</option>
          {values.map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      ))}
      {(query || Object.values(filters).some(Boolean)) && (
        <button className="link" onClick={clear}>
          Clear
        </button>
      )}
    </div>
  );
}
function Pagination({ table, total }) {
  const { pageIndex: i, pageSize: n } = table.getState().pagination;
  return (
    <footer>
      <span>
        {total ? i * n + 1 : 0}–{Math.min(total, (i + 1) * n)} of {total}
      </span>
      <label>
        Rows{" "}
        <select
          aria-label="Rows per page"
          value={n}
          onChange={(e) => table.setPageSize(Number(e.target.value))}
        >
          {[5, 10, 25, 50].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </label>
      <button
        aria-label="Previous page"
        disabled={!table.getCanPreviousPage()}
        onClick={() => table.previousPage()}
      >
        <ChevronLeft />
      </button>
      <button
        aria-label="Next page"
        disabled={!table.getCanNextPage()}
        onClick={() => table.nextPage()}
      >
        <ChevronRight />
      </button>
    </footer>
  );
}
export function Table({ rows, columns, options = {}, inspect }) {
  const params = new URLSearchParams(useLocation().search);
  const [q, search] = useState(() => params.get("q") || ""),
    [filters, filter] = useState(() =>
      Object.fromEntries(
        [...params].filter(([key]) => Object.hasOwn(options, key)),
      ),
    );
  const data = useMemo(
    () => rows.filter((r) => matches(r, q, filters)),
    [rows, q, filters],
  );
  const table = useReactTable({
    data,
    columns,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    getRowId: (r) => r.id,
  });
  return (
    <section className="panel dataGrid">
      <Filters
        query={q}
        search={search}
        options={options}
        filters={filters}
        filter={filter}
        clear={() => {
          search("");
          filter({});
        }}
      />
      <div className="scroll">
        <table>
          <thead>
            {table.getHeaderGroups().map((g) => (
              <tr key={g.id}>
                {g.headers.map((h) => {
                  const sort = h.column.getIsSorted(),
                    Icon =
                      sort === "asc"
                        ? ArrowUp
                        : sort === "desc"
                          ? ArrowDown
                          : ArrowUpDown;
                  return (
                    <th
                      key={h.id}
                      aria-sort={
                        sort
                          ? sort === "asc"
                            ? "ascending"
                            : "descending"
                          : "none"
                      }
                    >
                      <button onClick={h.column.getToggleSortingHandler()}>
                        {h.column.columnDef.header}
                        <Icon />
                      </button>
                    </th>
                  );
                })}
                <th />
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((row) => (
              <tr key={row.id} onClick={() => inspect(row.original)}>
                {row.getVisibleCells().map((c, i) => (
                  <td key={c.id} data-column={c.column.id}>
                    {i === 0 ? (
                      <>
                        <button className="link">{c.getValue()}</button>
                        {typeof row.original.observation === "string" && (
                          <small className="mobileExposure">
                            {row.original.observation}
                          </small>
                        )}
                        {c.column.columnDef.meta?.subtitle?.(row.original) && (
                          <small className="subline">
                            {c.column.columnDef.meta.subtitle(row.original)}
                          </small>
                        )}
                      </>
                    ) : (
                      <Cell cell={c} />
                    )}
                  </td>
                ))}
                <td>
                  <ChevronRight />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!data.length && (
        <State>
          {rows.length
            ? "No records match your filters."
            : "No records available."}
        </State>
      )}
      <Pagination table={table} total={data.length} />
    </section>
  );
}
