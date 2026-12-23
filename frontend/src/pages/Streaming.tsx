import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { GenerationForm, type GenerationInput } from "../components/GenerationForm";
import { Badge, Button, Card, Code } from "../components/ui";
import { errorMessage } from "../services/api";
import { streamGeneration } from "../services/stream";

export default function Streaming() {
  const client = useQueryClient();
  const [text, setText] = useState("");
  const [log, setLog] = useState<string[]>([]);
  const [final, setFinal] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const abort = useRef<AbortController | null>(null);
  useEffect(() => () => abort.current?.abort(), []);

  async function start(input: GenerationInput) {
    abort.current = new AbortController();
    setText(""); setLog([]); setFinal(null); setBusy(true);
    const note = (line: string) => setLog((lines) => [...lines, line]);
    try {
      await streamGeneration(input, ({ event, data }) => {
        if (event === "token") setText((t) => t + data.text);
        else if (event === "attempt") { setText(""); note(`Attempt ${data.attempt}: streaming`); }
        else if (event === "validation") note(data.errors.length ? `Validation failed: ${data.errors.map((e: any) => `${e.field}: ${e.message}`).join("; ")}` : "Validation passed");
        else if (event === "repair") note(data.instruction);
        else if (event === "critique") note(`Critic: ${data.verdict} ${data.reasons.join("; ")}`);
        else if (event === "final") setFinal(data);
      }, abort.current.signal);
      client.invalidateQueries();
    } catch (error) {
      if (!abort.current.signal.aborted) toast.error(errorMessage(error));
      note("Stream interrupted: output is not validated");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Card title="Request" actions={busy && <Button size="sm" variant="danger" onClick={() => abort.current?.abort()}>Stop</Button>}>
        <GenerationForm busy={busy} label="Stream" onSubmit={start} />
      </Card>
      <div className="space-y-4">
        <Card title="Live output" actions={<Badge value={final ? final.status : busy ? "streaming (unvalidated)" : "idle"} />}>
          <Code value={text || "Tokens appear here."} />
        </Card>
        {log.length > 0 && <Card title="Checks"><ol className="list-decimal space-y-1 pl-5 text-sm">{log.map((line, i) => <li key={i}>{line}</li>)}</ol></Card>}
        {final?.note && <Card title="Accepted note"><Code value={final.note} /></Card>}
        {final?.failure_reason && <p role="alert" className="text-sm text-bad">{final.failure_reason}</p>}
      </div>
    </div>
  );
}
