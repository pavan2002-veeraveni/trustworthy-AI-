import { API_BASE, getToken } from "./api";

export interface StreamEvent { event: string; data: any }

/** Split an SSE buffer into complete events plus the unfinished remainder. */
export function parseSse(buffer: string): { events: StreamEvent[]; rest: string } {
  const blocks = buffer.split("\n\n");
  const rest = blocks.pop() ?? "";
  const events = blocks.flatMap((block) => {
    const event = /^event: (.*)$/m.exec(block)?.[1];
    const data = /^data: (.*)$/m.exec(block)?.[1];
    return event && data ? [{ event, data: JSON.parse(data) }] : [];
  });
  return { events, rest };
}

/** EventSource cannot POST, so the stream is read with fetch. */
export async function streamGeneration(body: unknown, onEvent: (e: StreamEvent) => void, signal?: AbortSignal) {
  const token = getToken();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`${API_BASE}/generation/stream`, {
    method: "POST", headers, body: JSON.stringify(body), signal,
  });
  if (!response.ok || !response.body) {
    const payload = await response.json().catch(() => null);
    throw new Error(payload?.error?.message ?? `Stream failed (${response.status})`);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finished = false;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    const parsed = parseSse(buffer + decoder.decode(value, { stream: true }));
    buffer = parsed.rest;
    for (const e of parsed.events) {
      finished ||= e.event === "final";
      onEvent(e);
    }
  }
  if (!finished) throw new Error("The stream ended before the output was validated");
}
