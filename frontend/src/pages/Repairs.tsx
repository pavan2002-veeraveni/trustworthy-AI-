import { RunPicker, useSelectedRun } from "../components/RunViews";
import { Badge, Card, Code, Status } from "../components/ui";

export default function Repairs() {
  const { id, query } = useSelectedRun();
  const run = query.data;
  return (
    <div className="space-y-4">
      <RunPicker />
      {id && (
        <Card title="Repair history">
          <Status query={query} empty={run?.repairs.length === 0} />
          {run && <p className="mb-3 text-sm text-muted">Generation <code>{run.id}</code> · total attempts {run.attempts}</p>}
          {run?.repairs.map((r) => (
            <article key={r.id} className="mb-4 space-y-2 border-t border-line pt-3 text-sm">
              <p><strong>Attempt {r.attempt}</strong> rejected by {r.trigger} <Badge value={r.result} /></p>
              <p className="text-bad">{r.validation_error}</p>
              <p className="text-xs font-semibold text-muted">REPAIR INSTRUCTION SENT TO THE MODEL</p>
              <Code value={r.instruction ?? "None: the attempt budget was exhausted."} />
              {r.regenerated_output && <><p className="text-xs font-semibold text-muted">REGENERATED OUTPUT</p><Code value={r.regenerated_output} /></>}
            </article>
          ))}
        </Card>
      )}
    </div>
  );
}
