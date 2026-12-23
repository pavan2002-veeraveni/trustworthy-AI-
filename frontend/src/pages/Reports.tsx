import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bars } from "../components/charts";
import { Button, Card, Status } from "../components/ui";
import { downloadFile, errorMessage, get } from "../services/api";
import { useAuth } from "../services/auth";
import type { Metric } from "../types";

const STAFF_REPORTS = [
  ["retrieval", "Retrieval results (five queries)"],
  ["metrics", "Before/after metrics and attempt histogram"],
  ["traces", "Structured JSON traces (latest 100)"],
] as const;

async function download(name: string) {
  try {
    const url = URL.createObjectURL(new Blob([JSON.stringify(await get(`/reports/${name}`), null, 2)], { type: "application/json" }));
    Object.assign(document.createElement("a"), { href: url, download: `${name}.json` }).click();
    URL.revokeObjectURL(url);
  } catch (error) {
    toast.error(errorMessage(error));
  }
}

export default function Reports() {
  const { can } = useAuth();
  const canExportAll = can("reports:export_all");
  const query = useQuery({
    queryKey: ["report-metrics"],
    enabled: canExportAll,
    queryFn: () => get<{ attempt_histogram: object[]; variants: Metric[]; critic_improved: number }>("/reports/metrics"),
  });
  return (
    <div className="space-y-4">
      <Card title="Exports">
        <ul className="space-y-2">
          <li className="flex items-center justify-between gap-3 text-sm">
            <span>Generated release notes{!canExportAll && " (end-user audience)"}</span>
            <Button size="sm" variant="outline" onClick={() => download("notes")}>Download JSON</Button>
          </li>
          {canExportAll && STAFF_REPORTS.map(([name, title]) => (
            <li key={name} className="flex items-center justify-between gap-3 text-sm">
              <span>{title}</span>
              <Button size="sm" variant="outline" onClick={() => download(name)}>Download JSON</Button>
            </li>
          ))}
          {canExportAll && (
            <li className="flex items-center justify-between gap-3 text-sm">
              <span>Claim evaluation spreadsheet (latest run)</span>
              <Button size="sm" variant="outline" onClick={() => downloadFile("/reports/claims.csv", "claims.csv").catch((e) => toast.error(errorMessage(e)))}>Download CSV</Button>
            </li>
          )}
        </ul>
      </Card>
      {canExportAll && <Status query={query} />}
      {canExportAll && query.data && (
        <Card title={`Repair attempt histogram · notes improved by critic: ${query.data.critic_improved}`}>
          <Bars data={query.data.attempt_histogram} x="attempts" series={[{ key: "runs", name: "Runs", color: "var(--primary)" }]} />
        </Card>
      )}
    </div>
  );
}
