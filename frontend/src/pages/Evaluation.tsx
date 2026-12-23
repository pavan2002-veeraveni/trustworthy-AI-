import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { Bars } from "../components/charts";
import { Badge, Button, Card, Pager, Status, Table } from "../components/ui";
import { downloadFile, errorMessage, getPage, post } from "../services/api";
import { useAuth } from "../services/auth";
import type { Claim, Evaluation as Run, Metric } from "../types";

const LABELS = ["SUPPORTED", "UNSUPPORTED", "CONTRADICTED"];

export default function Evaluation() {
  const { can } = useAuth();
  const canLabel = can("evaluation:label");
  const client = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [filter, setFilter] = useState({ page: 1, q: "", variant: "", label: "" });
  const runs = useQuery({
    queryKey: ["evaluations"], queryFn: () => getPage<Run[]>("/evaluation", { page_size: 20 }),
    refetchInterval: (query) => (query.state.data?.data.some((r) => r.status === "running") ? 2000 : false),
  });
  const id = selected ?? runs.data?.data[0]?.id ?? null;
  const status = runs.data?.data.find((r) => r.id === id)?.status;
  const detail = useQuery({
    queryKey: ["evaluation", id, filter, status], enabled: !!id,
    queryFn: () => getPage<Run & { variants: Metric[]; claims: Claim[] }>(`/evaluation/${id}`, { ...filter, page_size: 15 }),
  });
  const start = useMutation({
    mutationFn: () => post<Run>("/evaluation/run", { sample_size: 30 }),
    onSuccess: (run) => { setSelected(run.id); client.invalidateQueries(); toast.success("Evaluation started"); },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const relabel = useMutation({
    mutationFn: (v: { claim: string; label: string }) => post(`/evaluation/claims/${v.claim}/label`, { label: v.label }),
    onSuccess: () => client.invalidateQueries(),
    onError: (error) => toast.error(errorMessage(error)),
  });
  const data = detail.data?.data;
  const set = (patch: Partial<typeof filter>) => setFilter({ ...filter, page: 1, ...patch });

  return (
    <div className="space-y-4">
      <Card title="Evaluation runs" actions={<Button disabled={start.isPending || status === "running"} onClick={() => start.mutate()}>Run held-out evaluation (30 × 2)</Button>}>
        <Status query={runs} empty={runs.data?.data.length === 0} />
        <Table head={["Run", "Status", "Provider", "Judge", "Mitigation"]}>
          {runs.data?.data.map((r) => (
            <tr key={r.id} className={r.id === id ? "bg-bg" : ""}>
              <td><button className="text-primary underline" onClick={() => setSelected(r.id)}>{new Date(r.created_at).toLocaleString()}</button></td>
              <td><Badge value={r.status} /></td><td>{r.provider}</td><td>{r.judge}</td><td>{r.mitigation}</td>
            </tr>
          ))}
        </Table>
      </Card>
      {data && (
        <>
          {data.provider === "mock" && <p className="rounded-md border border-warn p-3 text-sm text-warn">Simulated run: the mock provider sets these hallucination rates. They are not a measurement of a real model.</p>}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Metrics">
              <Table head={["Variant", "Claims", "Supported", "Unsupported", "Contradicted", "Rate", "Severity"]}>
                {data.variants.map((m) => (
                  <tr key={m.variant}><td>{m.variant}</td><td>{m.total_claims}</td><td>{m.supported}</td><td>{m.unsupported}</td><td>{m.contradicted}</td><td>{m.hallucination_rate}%</td><td>{m.severity_score}</td></tr>
                ))}
              </Table>
            </Card>
            <Card title="Before and after">
              <Bars data={data.variants} x="variant" series={[{ key: "unsupported", name: "Unsupported", color: "var(--warn)" }, { key: "contradicted", name: "Contradicted", color: "var(--bad)" }]} />
            </Card>
          </div>
          <Card title="Claims" actions={<Button variant="outline" onClick={() => downloadFile(`/reports/claims.csv?evaluation_id=${data.id}`, "claims.csv").catch((e) => toast.error(errorMessage(e)))}>Export CSV</Button>}>
            <div className="mb-2 flex flex-wrap gap-2">
              <input aria-label="Search claims" className="min-w-48 flex-1" placeholder="Search claims" value={filter.q} onChange={(e) => set({ q: e.target.value })} />
              <select aria-label="Variant" className="w-40" value={filter.variant} onChange={(e) => set({ variant: e.target.value })}><option value="">All variants</option><option>baseline</option><option>mitigated</option></select>
              <select aria-label="Label" className="w-44" value={filter.label} onChange={(e) => set({ label: e.target.value })}><option value="">All labels</option>{LABELS.map((l) => <option key={l}>{l}</option>)}</select>
            </div>
            <Table head={["Variant / case", "Claim", "Evidence", "Label (change to override)"]}>
              {data.claims.map((c) => (
                <tr key={c.id}>
                  <td>{c.variant}<br /><span className="text-muted">{c.case_id}</span></td>
                  <td>{c.text}</td>
                  <td className="max-w-md"><details><summary className="cursor-pointer text-primary">{c.cited_ids.join(", ")}</summary>{c.evidence}</details></td>
                  <td>
                    <select aria-label={`Label for ${c.text}`} disabled={!canLabel} value={c.label} onChange={(e) => relabel.mutate({ claim: c.id, label: e.target.value })}>{LABELS.map((l) => <option key={l}>{l}</option>)}</select>
                    <span className="text-xs text-muted">{c.label_source}: {c.reason}{!canLabel && " (admin only to override)"}</span>
                  </td>
                </tr>
              ))}
            </Table>
            <Pager page={filter.page} size={15} total={detail.data!.meta.total} onPage={(page) => setFilter({ ...filter, page })} />
          </Card>
        </>
      )}
      {id && !data && <Status query={detail} />}
    </div>
  );
}
