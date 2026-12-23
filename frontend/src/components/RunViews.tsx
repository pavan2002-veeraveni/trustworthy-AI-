import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { get, getPage } from "../services/api";
import type { Run, RunDetail, Validation } from "../types";
import { Badge, Card, Check, Code, Pager, Status, Table } from "./ui";

/** Searchable, paginated list of generation runs; the selection lives in the URL (?id=). */
export function RunPicker() {
  const [params, setParams] = useSearchParams();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const query = useQuery({
    queryKey: ["runs", page, q, status],
    queryFn: () => getPage<Run[]>("/generation", { page, page_size: 8, q, status }),
  });
  return (
    <Card title="Generations">
      <div className="mb-2 flex gap-2">
        <input aria-label="Search generations" placeholder="Search title or ID" value={q}
          onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <select aria-label="Filter by status" className="max-w-36" value={status}
          onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All</option><option>accepted</option><option>failed</option>
        </select>
      </div>
      <Status query={query} empty={query.data?.data.length === 0} />
      <Table head={["Title", "Source", "Status", "Attempts", "Created"]}>
        {query.data?.data.map((r) => (
          <tr key={r.id} className={params.get("id") === r.id ? "bg-bg" : ""}>
            <td><button className="text-left text-primary underline" onClick={() => setParams({ id: r.id })}>{r.title}</button></td>
            <td className="text-muted">{r.purpose}</td>
            <td><Badge value={r.status} /></td>
            <td>{r.attempts}</td>
            <td>{new Date(r.created_at).toLocaleString()}</td>
          </tr>
        ))}
      </Table>
      {query.data && <Pager page={page} size={8} total={query.data.meta.total} onPage={setPage} />}
    </Card>
  );
}

export function useSelectedRun() {
  const [params] = useSearchParams();
  const id = params.get("id");
  return { id, query: useQuery({ queryKey: ["run", id], enabled: !!id, queryFn: () => get<RunDetail>(`/generation/${id}`) }) };
}

export function ValidationView({ v }: { v: Omit<Validation, "attempt"> & { attempt?: number } }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        {v.attempt && <strong>Attempt {v.attempt}</strong>}
        <span>Schema <Check name="schema" value={v.schema_ok} /></span>
        <span>Citations <Check name="citations" value={v.citation_ok} /></span>
        <span>Grounding <Check name="grounding" value={v.grounding_ok} /></span>
        <span>Final <Badge value={v.accepted ? "accepted" : "failed"} /></span>
      </div>
      {v.errors.length > 0 && (
        <ul className="list-disc pl-5 text-sm text-bad">
          {v.errors.map((e, i) => <li key={i}><code>{e.field}</code>: {e.message}</li>)}
        </ul>
      )}
      <div className="grid gap-3 lg:grid-cols-2">
        <div><p className="mb-1 text-xs font-semibold text-muted">RAW OUTPUT</p><Code value={v.raw_output} /></div>
        <div><p className="mb-1 text-xs font-semibold text-muted">PARSED OUTPUT</p><Code value={v.parsed ?? "Could not parse"} /></div>
      </div>
      {v.grounding.length > 0 && (
        <Table head={["Claim", "Cited", "Verdict"]}>
          {v.grounding.map((g, i) => (
            <tr key={i}><td>{g.text}</td><td>{g.cited_ids.join(", ")}</td><td><Badge value={g.label} title={g.reason} /></td></tr>
          ))}
        </Table>
      )}
    </div>
  );
}
