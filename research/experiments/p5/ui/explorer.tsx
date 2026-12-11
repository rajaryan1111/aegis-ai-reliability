import {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";

type Evidence = {table: HTMLTableElement; label: string; rows: HTMLTableRowElement[]};

function EvidenceFilter({table, label, rows}: Evidence) {
  const [query, setQuery] = useState("");
  const needle = query.trim().toLowerCase();
  const matches = rows.filter(row =>
    Array.from(row.cells).some(cell => cell.textContent.toLowerCase().includes(needle))
  );

  useEffect(() => {
    const visible = new Set(matches);
    for (const row of rows) row.hidden = !visible.has(row);
    return () => { for (const row of rows) row.hidden = false; };
  }, [rows, matches]);

  useEffect(() => {
    // Direct evidence links must reveal the cited row even after filtering.
    if (table.id !== "observations") return;
    const reveal = (event: MouseEvent) => {
      if (!(event.target instanceof HTMLAnchorElement)) return;
      if (!event.target.hash.startsWith("#minute-")) return;
      const details = table.closest("details");
      if (details) details.open = true;
      setQuery("");
    };
    document.addEventListener("click", reveal);
    return () => document.removeEventListener("click", reveal);
  }, [table]);

  return <div className="filters">
    <label>Filter {label}
      <input type="search" autoComplete="off" aria-controls={table.id}
        value={query} onChange={event => setQuery(event.target.value)}/>
    </label>
    <button type="button" aria-label={`Clear ${label} filter`}
      disabled={!query} onClick={() => setQuery("")}>Clear</button>
    <span role="status">{matches.length} of {rows.length} rows</span>
  </div>;
}

for (const [id, label] of [["observations", "observations"], ["transitions", "audit history"]]) {
  const table = document.getElementById(id);
  const target = document.getElementById(id + "-filter");
  if (!(table instanceof HTMLTableElement) || !target) continue;
  const rows = Array.from(table.tBodies[0].rows).filter(row => row.cells.length > 1);
  if (rows.length) createRoot(target).render(<EvidenceFilter table={table} label={label} rows={rows}/>);
}
