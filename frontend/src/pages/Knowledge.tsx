import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, Code, Pager, Status, Table } from "../components/ui";
import { errorMessage, get, getPage, http, post } from "../services/api";
import { useAuth } from "../services/auth";
import type { Doc } from "../types";

export default function Knowledge() {
  const { can } = useAuth();
  const canWrite = can("documents:write");
  const canDelete = can("documents:delete");
  const client = useQueryClient();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const list = useQuery({ queryKey: ["documents", page, q], queryFn: () => getPage<Doc[]>("/documents", { page, page_size: 10, q }) });
  const preview = useQuery({
    queryKey: ["document", open], enabled: !!open,
    queryFn: () => get<Doc & { content: string; chunks: { id: string; text: string }[] }>(`/documents/${open}`),
  });
  const done = (message: string) => ({
    onSuccess: () => { toast.success(message); client.invalidateQueries(); },
    onError: (error: unknown) => { toast.error(errorMessage(error)); },
  });
  const upload = useMutation({
    mutationFn: async (files: File[]) => {
      for (const file of files) {
        const form = new FormData();
        form.append("file", file);
        await http.post("/documents/upload", form);
      }
    }, ...done("Upload complete"),
  });
  const seed = useMutation({ mutationFn: () => post("/documents/seed"), ...done("Sample corpus indexed") });
  const remove = useMutation({ mutationFn: (id: string) => http.delete(`/documents/${id}`), ...done("Document deleted") });

  return (
    <div className="space-y-4">
      {canWrite && (
        <Card title="Add documents" actions={<Button variant="outline" disabled={seed.isPending} onClick={() => seed.mutate()}>Index sample corpus</Button>}>
          <label htmlFor="files">Upload .txt files (UTF-8, up to 200 KB each)</label>
          <input id="files" type="file" accept=".txt,text/plain" multiple disabled={upload.isPending}
            onChange={(e) => { if (e.target.files?.length) upload.mutate([...e.target.files]); e.target.value = ""; }} />
          {upload.isPending && <p role="status" className="mt-2 text-sm text-muted">Chunking and indexing…</p>}
        </Card>
      )}
      <Card title="Documents">
        <input aria-label="Search documents" className="mb-2" placeholder="Search by file name" value={q}
          onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <Status query={list} empty={list.data?.data.length === 0} />
        <Table head={["File", "Indexing", "Chunks", "Characters", "Embedding model", ""]}>
          {list.data?.data.map((d) => (
            <tr key={d.id}>
              <td>{d.filename}</td><td><Badge value={d.status} title={d.error ?? ""} /></td><td>{d.chunk_count}</td>
              <td>{d.size}</td><td>{d.embedding_model}</td>
              <td className="whitespace-nowrap">
                <Button size="sm" variant="outline" onClick={() => setOpen(d.id)}>Preview</Button>{" "}
                {canDelete && (
                  <Button size="sm" variant="danger" onClick={() => window.confirm(`Delete ${d.filename}?`) && remove.mutate(d.id)}>Delete</Button>
                )}
              </td>
            </tr>
          ))}
        </Table>
        {list.data && <Pager page={page} size={10} total={list.data.meta.total} onPage={setPage} />}
      </Card>
      {open && preview.data && (
        <Card title={preview.data.filename} actions={<Button size="sm" variant="ghost" onClick={() => setOpen(null)}>Close</Button>}>
          {preview.data.chunks.map((c) => <div key={c.id} className="mb-2"><p className="text-xs font-semibold text-primary">{c.id}</p><Code value={c.text} /></div>)}
        </Card>
      )}
    </div>
  );
}
