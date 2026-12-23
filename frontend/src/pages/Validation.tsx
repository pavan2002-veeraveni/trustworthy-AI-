import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { RunPicker, useSelectedRun, ValidationView } from "../components/RunViews";
import { Button, Card, Status } from "../components/ui";
import { errorMessage, post } from "../services/api";
import type { Validation as Result } from "../types";

export default function Validation() {
  const { id, query } = useSelectedRun();
  const [raw, setRaw] = useState("");
  const check = useMutation({
    mutationFn: () => post<Result>("/validation/validate", { raw_output: raw }),
    onError: (error) => toast.error(errorMessage(error)),
  });
  return (
    <div className="space-y-4">
      <RunPicker />
      {id && (
        <Card title="Validation by attempt">
          <Status query={query} />
          <div className="space-y-6">{query.data?.validations.map((v) => <ValidationView key={v.id} v={v} />)}</div>
        </Card>
      )}
      <Card title="Validate pasted output">
        <textarea aria-label="Raw output" rows={6} value={raw} onChange={(e) => setRaw(e.target.value)} placeholder='{"title": "..."}' />
        <Button className="mt-2" disabled={!raw.trim() || check.isPending} onClick={() => check.mutate()}>Validate</Button>
        {check.data && <div className="mt-4"><ValidationView v={{ ...check.data, attempt: undefined }} /></div>}
      </Card>
    </div>
  );
}
