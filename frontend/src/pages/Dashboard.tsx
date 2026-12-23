import { useQuery } from "@tanstack/react-query";
import { Bars } from "../components/charts";
import { Card, Status } from "../components/ui";
import { get } from "../services/api";
import type { Dashboard as Data } from "../types";

const show = (value: number | null, suffix = "") => (value == null ? "—" : `${value}${suffix}`);

export default function Dashboard() {
  const query = useQuery({ queryKey: ["dashboard"], queryFn: () => get<Data>("/analytics/dashboard") });
  if (!query.data) return <Status query={query} />;
  const { totals: t, activity, validation, attempts, hallucination } = query.data;
  const cards = [
    ["Generation requests", t.requests], ["Successful", t.successful], ["Failed", t.failed],
    ["Schema success", show(t.schema_success_rate, "%")], ["Citation success", show(t.citation_success_rate, "%")],
    ["Avg repair attempts", show(t.avg_repair_attempts)], ["Hallucination rate", show(t.hallucination_rate, "%")],
    ["Documents indexed", t.documents_indexed],
  ];
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {cards.map(([name, value]) => (
          <Card key={name}><p className="text-xs text-muted">{name}</p><p className="mt-1 text-2xl font-bold">{value}</p></Card>
        ))}
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Generation activity">
          <Bars data={activity} x="date" stacked series={[{ key: "accepted", name: "Accepted", color: "var(--ok)" }, { key: "failed", name: "Failed", color: "var(--bad)" }]} />
        </Card>
        <Card title="Validation results">
          <Bars data={validation} x="check" series={[{ key: "passed", name: "Passed", color: "var(--ok)" }, { key: "failed", name: "Failed", color: "var(--bad)" }]} />
        </Card>
        <Card title="Attempts needed">
          <Bars data={attempts} x="attempts" series={[{ key: "runs", name: "Runs", color: "var(--primary)" }]} />
        </Card>
        <Card title="Hallucination: baseline vs mitigated">
          <Bars data={hallucination} x="variant" series={[{ key: "hallucination_rate", name: "Rate %", color: "var(--warn)" }]} />
        </Card>
      </div>
    </div>
  );
}
