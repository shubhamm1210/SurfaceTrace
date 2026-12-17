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
import { State } from "./Common";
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
  const [q, search] = useState(""),
    [filters, filter] = useState({});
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
    <section className="panel">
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
                  <td key={c.id}>
                    {i === 0 ? (
                      <button className="link">{c.getValue()}</button>
                    ) : (
                      flexRender(c.column.columnDef.cell, c.getContext())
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
