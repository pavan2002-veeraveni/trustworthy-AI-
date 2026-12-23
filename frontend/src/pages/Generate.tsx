import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { GenerationForm, type GenerationInput } from "../components/GenerationForm";
import { Badge, Card, Check, Code } from "../components/ui";
import { errorMessage, post } from "../services/api";
import type { RunDetail } from "../types";

export default function Generate() {
  const client = useQueryClient();
  const mutation = useMutation({
    mutationFn: (input: GenerationInput) => post<RunDetail>("/generation/generate", input),
    onSuccess: (run) => {
      client.invalidateQueries();
      if (run.status === "accepted") toast.success("Release note accepted");
      else toast.error("Generation failed validation");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const run = mutation.data;
  const last = run?.validations.at(-1);
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Card title="Request">
        <GenerationForm busy={mutation.isPending} label="Generate" onSubmit={(input) => mutation.mutate(input)} />
      </Card>
      <Card title="Result">
        {mutation.isPending && <p role="status" className="animate-pulse text-sm text-muted">Retrieving, generating and validating…</p>}
        {mutation.isError && <p role="alert" className="text-sm text-bad">{errorMessage(mutation.error)}</p>}
        {!run && !mutation.isPending && !mutation.isError && <p className="text-sm text-muted">Submit a request to run the pipeline.</p>}
        {run && (
          <div className="space-y-3 text-sm">
            <p>Status <Badge value={run.status} /> · {run.attempts} attempt(s) · {run.critiques} critique(s)</p>
            {run.failure_reason && <p className="text-bad">{run.failure_reason}</p>}
            {last && (
              <p>Schema <Check name="schema" value={last.schema_ok} /> Citations <Check name="citations" value={last.citation_ok} /> Grounding <Check name="grounding" value={last.grounding_ok} /></p>
            )}
            {run.note && <Code value={run.note} />}
            {run.note && (
              <div>
                <h3 className="font-semibold">Citation references</h3>
                {run.note.citations.map((id) => (
                  <details key={id} className="mt-1">
                    <summary className="cursor-pointer text-primary">{id}</summary>
                    <p className="mt-1 text-muted">{run.retrieved.find((c) => c.id === id)?.text}</p>
                  </details>
                ))}
              </div>
            )}
            <p className="flex gap-4 text-primary underline">
              <Link to={`/validation?id=${run.id}`}>Validation detail</Link>
              <Link to={`/repairs?id=${run.id}`}>Repair history</Link>
              <Link to={`/traces?q=${run.id}`}>Trace</Link>
            </p>
          </div>
        )}
      </Card>
    </div>
  );
}
