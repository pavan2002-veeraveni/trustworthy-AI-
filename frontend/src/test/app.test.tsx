import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { GenerationForm } from "../components/GenerationForm";
import Dashboard from "../pages/Dashboard";
import Generate from "../pages/Generate";
import { http } from "../services/api";
import { AuthProvider } from "../services/auth";
import { parseSse } from "../services/stream";

const mount = (ui: ReactElement) =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <AuthProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );

async function fillAndSubmit() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Release note title"), "Rate limits");
  await user.type(screen.getByLabelText("Prompt"), "What changed in limits?");
  await user.click(screen.getByRole("button", { name: "Generate" }));
}

describe("form validation", () => {
  it("blocks empty submissions with messages", async () => {
    const submit = vi.fn();
    mount(<GenerationForm onSubmit={submit} busy={false} label="Generate" />);
    await userEvent.click(screen.getByRole("button", { name: "Generate" }));
    expect(await screen.findAllByRole("alert")).toHaveLength(2);
    expect(submit).not.toHaveBeenCalled();
  });
});

describe("generation workspace", () => {
  it("posts the request and shows the accepted note with citations", async () => {
    const post = vi.spyOn(http, "post").mockResolvedValue({
      data: { data: {
        id: "1", status: "accepted", attempts: 2, critiques: 1, failure_reason: null,
        validations: [{ schema_ok: true, citation_ok: true, grounding_ok: true }],
        note: { title: "Rate limits", citations: ["limits#0"] }, retrieved: [{ id: "limits#0", text: "600 per minute" }],
      } },
    });
    mount(<Generate />);
    await fillAndSubmit();
    expect(await screen.findByText("limits#0")).toBeInTheDocument();
    expect(screen.getByText("accepted")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/generation/generate", expect.objectContaining({ title: "Rate limits" }));
  });

  it("shows the backend error message", async () => {
    vi.spyOn(http, "post").mockRejectedValue({ isAxiosError: true, response: { data: { error: { message: "Too many requests" } } } });
    mount(<Generate />);
    await fillAndSubmit();
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many requests");
  });
});

describe("dashboard", () => {
  it("renders metrics from the API", async () => {
    vi.spyOn(http, "get").mockResolvedValue({ data: { data: {
      totals: { requests: 42, successful: 40, failed: 2, schema_success_rate: 91.5, citation_success_rate: null, avg_repair_attempts: 0.2, hallucination_rate: null, documents_indexed: 22 },
      simulated: true, activity: [], validation: [], attempts: [], hallucination: [],
    } } });
    mount(<Dashboard />);
    await waitFor(() => expect(screen.getByText("42")).toBeInTheDocument());
    expect(screen.getByText("91.5%")).toBeInTheDocument();
    expect(screen.getAllByText("—")).toHaveLength(2);
  });
});

describe("SSE parsing", () => {
  it("keeps an incomplete event for the next chunk", () => {
    const { events, rest } = parseSse('event: token\ndata: {"text":"a"}\n\nevent: fin');
    expect(events).toEqual([{ event: "token", data: { text: "a" } }]);
    expect(rest).toBe("event: fin");
  });
});
