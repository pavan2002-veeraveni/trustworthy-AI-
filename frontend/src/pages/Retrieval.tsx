import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { Button, Card, Table } from "../components/ui";
import { errorMessage, post } from "../services/api";
import type { Chunk } from "../types";

export default function Retrieval() {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(4);
  const search = useMutation({
    mutationFn: () => post<Chunk[]>("/retrieval/search", { query, top_k: topK }),
    onError: (error) => toast.error(errorMessage(error)),
  });
  return (
    <div className="space-y-4">
      <Card title="Search the corpus">
        <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); search.mutate(); }}>
          <input aria-label="Search query" className="min-w-56 flex-1" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="webhook retries" />
          <select aria-label="Top K" className="w-28" value={topK} onChange={(e) => setTopK(Number(e.target.value))}>
            {[1, 2, 3, 4, 5, 6, 8, 10].map((k) => <option key={k} value={k}>Top {k}</option>)}
          </select>
          <Button disabled={query.trim().length < 2 || search.isPending}>Search</Button>
        </form>
      </Card>
      {search.data && (
        <Card title="Retrieved chunks">
          {search.data.length === 0 && <p className="text-sm text-muted">No indexed chunks. Add documents first.</p>}
          <Table head={["Chunk ID", "Score", "Document", "Source text"]}>
            {search.data.map((c) => <tr key={c.id}><td className="font-mono text-xs">{c.id}</td><td>{c.score.toFixed(3)}</td><td>{c.document}</td><td>{c.text}</td></tr>)}
          </Table>
        </Card>
      )}
    </div>
  );
}
