import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Badge, Card, Code, Pager, Status, Table } from "../components/ui";
import { getPage } from "../services/api";
import type { Trace } from "../types";

export default function Traces() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const [page, setPage] = useState(1);
  const query = useQuery({ queryKey: ["traces", page, q], queryFn: () => getPage<Trace[]>("/traces", { page, page_size: 15, q }) });
  return (
    <Card title="Agent execution steps">
      <input aria-label="Search traces" className="mb-2" placeholder="Agent name or generation ID" value={q}
        onChange={(e) => { setParams(e.target.value ? { q: e.target.value } : {}); setPage(1); }} />
      <Status query={query} empty={query.data?.data.length === 0} />
      <Table head={["Time", "Generation", "Step", "Agent", "Status", "Duration", "Input / output / error"]}>
        {query.data?.data.map((t) => (
          <tr key={t.id}>
            <td className="whitespace-nowrap">{new Date(t.created_at).toLocaleTimeString()}</td>
            <td><button className="font-mono text-xs text-primary underline" onClick={() => setParams({ q: t.run_id })}>{t.run_id.slice(0, 8)}</button></td>
            <td>{t.step}</td><td>{t.agent}</td><td><Badge value={t.status} /></td><td>{t.duration_ms.toFixed(1)} ms</td>
            <td className="max-w-md">
              <details><summary className="cursor-pointer text-primary">Show</summary><Code value={{ input: t.input, output: t.output, error: t.error }} /></details>
            </td>
          </tr>
        ))}
      </Table>
      {query.data && <Pager page={page} size={15} total={query.data.meta.total} onPage={setPage} />}
    </Card>
  );
}
