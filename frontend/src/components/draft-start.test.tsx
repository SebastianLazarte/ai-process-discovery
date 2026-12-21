// RS-99: review an AI draft before saving it. Other drafts the steps from a description;
// every value the AI suggested carries the AI badge until the person keeps or changes it.
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { fakeApi } from "@/test/fake-api";
import type { Reply } from "@/test/fake-api";
import { processDraft, processRead, sectorTemplates } from "@/test/fixtures";
import { push, renderWithProviders } from "@/test/render";

import { TemplateStart } from "./template-start";

vi.mock("next/navigation", async () => ({ useRouter: () => ({ push }) }));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  push.mockReset();
});

const META = { version: "2.5.0", public_demo: true, process_drafts_enabled: true };
const CREATED_ID = "44444444-4444-4444-8444-444444444444";
const UNAVAILABLE = "The AI draft is not available right now. Describe the process step by step.";

function serve(draft: Reply, extra: Parameters<typeof fakeApi>[0] = {}) {
  return fakeApi({
    "GET /meta": { body: META },
    "GET /process-templates": { body: [sectorTemplates()] },
    "POST /process-drafts": draft,
    ...extra,
  });
}

async function describeOther(text = "We receive supplier invoices by email and pay them.") {
  const sectors = screen.getByRole("combobox", { name: "Sector" });
  await within(sectors).findByRole("option", { name: "Manufacturing" });
  fireEvent.change(sectors, { target: { value: "other" } });
  const describe = await screen.findByRole("region", { name: "Describe the process" });
  fireEvent.change(within(describe).getByLabelText("Description", { exact: false }), {
    target: { value: text },
  });
  fireEvent.click(within(describe).getByRole("button", { name: "Draft with AI" }));
}

async function review() {
  return screen.findByRole("region", { name: "Review the AI draft" });
}

function control(scope: HTMLElement, label: string | RegExp) {
  return within(scope).getByLabelText(label, { exact: false }) as HTMLInputElement;
}

/** True while the control is described by the AI badge. */
function suggested(element: HTMLElement): boolean {
  return (element.getAttribute("aria-describedby") ?? "")
    .split(" ")
    .some((id) => document.getElementById(id)?.textContent === "AI suggestion");
}

function step(scope: HTMLElement, name: string) {
  return within(scope).getByRole("group", { name });
}

function keepAll(scope: HTMLElement) {
  for (const button of within(scope).getAllByRole("button", { name: "Keep AI values" })) {
    fireEvent.click(button);
  }
}

describe("RS-99.1: the review of an AI draft", () => {
  it("shows each suggested value with the AI badge", async () => {
    serve({ body: processDraft() });
    renderWithProviders(<TemplateStart />);

    await describeOther();

    const screen_ = await review();
    expect(control(screen_, /^Name/).value).toBe("Supplier invoice payment");
    expect(suggested(control(screen_, /^Name/))).toBe(true);
    const first = step(screen_, "1. Receive the invoice");
    expect(control(first, "Step name").value).toBe("Receive the invoice");
    expect(control(first, "Rule clarity").value).toBe("MEDIUM");
    expect(control(first, "Handles sensitive data").checked).toBe(false);
    for (const label of ["Step name", "Responsible role", "Rule clarity", "Input type"]) {
      expect(suggested(control(first, label))).toBe(true);
    }
    // A flag the AI left off is a suggestion too: it says the step needs no control.
    expect(suggested(control(first, "Handles sensitive data"))).toBe(true);
  });

  it("drops the badge of a value I change and leaves the others", async () => {
    serve({ body: processDraft() });
    renderWithProviders(<TemplateStart />);
    await describeOther();
    const first = step(await review(), "1. Receive the invoice");

    fireEvent.change(control(first, "Rule clarity"), { target: { value: "HIGH" } });

    expect(suggested(control(first, "Rule clarity"))).toBe(false);
    expect(suggested(control(first, "Repetitiveness"))).toBe(true);
  });

  it("drops every badge of a step when I keep its AI values", async () => {
    serve({ body: processDraft() });
    renderWithProviders(<TemplateStart />);
    await describeOther();
    const screen_ = await review();
    const first = step(screen_, "1. Receive the invoice");

    fireEvent.click(within(first).getByRole("button", { name: "Keep AI values" }));

    expect(within(first).queryByText("AI suggestion")).toBeNull();
    expect(within(first).queryByRole("button", { name: "Keep AI values" })).toBeNull();
    expect(suggested(control(step(screen_, "2. Approve the payment"), "Criticality"))).toBe(true);
  });

  it("keeps Create process disabled while a value still carries the badge", async () => {
    serve({ body: processDraft() });
    renderWithProviders(<TemplateStart />);
    await describeOther();
    const screen_ = await review();
    const create = within(screen_).getByRole("button", { name: "Create process" });

    expect((create as HTMLButtonElement).disabled).toBe(true);
    expect(within(screen_).getByText(/still carry the AI badge/)).toBeDefined();

    keepAll(screen_);

    expect((create as HTMLButtonElement).disabled).toBe(false);
    expect(within(screen_).queryByText(/still carry the AI badge/)).toBeNull();
  });

  it("creates the process with the values I kept and the ones I changed", async () => {
    let body: Record<string, unknown> = {};
    const calls = serve(
      { body: processDraft() },
      {
        "POST /processes": async (request) => {
          body = await request.json();
          return { status: 201, body: processRead({ id: CREATED_ID }) };
        },
      },
    );
    renderWithProviders(<TemplateStart />);
    await describeOther();
    const screen_ = await review();
    const first = step(screen_, "1. Receive the invoice");
    fireEvent.change(control(first, "Rule clarity"), { target: { value: "HIGH" } });
    keepAll(screen_);
    fireEvent.change(control(screen_, "Executions per month"), { target: { value: "120" } });
    for (const name of ["1. Receive the invoice", "2. Approve the payment"]) {
      fireEvent.change(control(step(screen_, name), "Minutes per execution"), {
        target: { value: "6" },
      });
    }

    fireEvent.click(within(screen_).getByRole("button", { name: "Create process" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith(`/processes/${CREATED_ID}`));
    expect(calls).toContain("POST /processes");
    expect(body).toMatchObject({ name: "Supplier invoice payment", executions_per_month: "120" });
    const steps = body.steps as Record<string, unknown>[];
    expect(steps[0]).toMatchObject({
      name: "Receive the invoice",
      rule_clarity: "HIGH",
      repetitiveness: "HIGH",
      tools: ["Shared mailbox"],
      minutes_per_execution: "6",
    });
    expect(steps[1]).toMatchObject({ requires_human_approval: true, criticality: "HIGH" });
  });
});

describe("RS-99.2: creating the process from a reviewed draft", () => {
  it("leaves minutes and executions empty and asks me for them", async () => {
    const calls = serve({ body: processDraft() });
    renderWithProviders(<TemplateStart />);
    await describeOther();
    const screen_ = await review();
    keepAll(screen_);

    expect(control(screen_, "Executions per month").value).toBe("");
    const first = step(screen_, "1. Receive the invoice");
    expect(control(first, "Minutes per execution").value).toBe("");

    fireEvent.click(within(screen_).getByRole("button", { name: "Create process" }));

    expect(await within(screen_).findByText("Enter the executions per month.")).toBeDefined();
    expect(within(first).getByText("Enter the minutes per execution.")).toBeDefined();
    expect(calls).not.toContain("POST /processes");
  });
});

describe("RS-99.3: when the AI cannot draft", () => {
  it("opens the manual form with the reason when the LLM is unavailable", async () => {
    serve({ status: 503, body: { detail: UNAVAILABLE, code: "draft_unavailable" } });
    renderWithProviders(<TemplateStart />);

    await describeOther();

    const manual = await screen.findByRole("region", { name: "Process" });
    expect(within(manual).getByRole("note").textContent).toContain(UNAVAILABLE);
    expect(control(manual, "Name").value).toBe("");
    expect(screen.queryByRole("region", { name: "Describe the process" })).toBeNull();
    // The note says it once: no toast repeats it.
    expect(screen.queryByRole("status")?.textContent ?? "").not.toContain(UNAVAILABLE);
  });

  it("opens the manual form with the reason when today's drafts are used up", async () => {
    const quota = "Today's AI drafts are used up. Describe the process step by step.";
    serve({ status: 429, body: { detail: quota, code: "draft_quota" } });
    renderWithProviders(<TemplateStart />);

    await describeOther();

    const manual = await screen.findByRole("region", { name: "Process" });
    expect(within(manual).getByRole("note").textContent).toContain(quota);
  });

  it("opens the manual form with a sentence when Nginx limits the requests", async () => {
    serve({ status: 429, text: "<html>429</html>", contentType: "text/html" });
    renderWithProviders(<TemplateStart />);

    await describeOther();

    const manual = await screen.findByRole("region", { name: "Process" });
    expect(within(manual).getByRole("note").textContent).toContain("Too many requests");
  });
});

describe("Describing a process for the AI", () => {
  it("keeps the description and shows why when it does not read as a process", async () => {
    const reason = "This does not read as a business process.";
    serve({ status: 422, body: { detail: reason, code: "not_a_process" } });
    renderWithProviders(<TemplateStart />);

    await describeOther("Write me a poem about the sea.");

    const describe = screen.getByRole("region", { name: "Describe the process" });
    expect(await within(describe).findByText(reason)).toBeDefined();
    expect(control(describe, "Description").value).toBe("Write me a poem about the sea.");
  });

  it("opens the manual form without a draft when I choose to fill it in by hand", async () => {
    const calls = serve({ body: processDraft() });
    renderWithProviders(<TemplateStart />);
    const sectors = screen.getByRole("combobox", { name: "Sector" });
    await within(sectors).findByRole("option", { name: "Manufacturing" });
    fireEvent.change(sectors, { target: { value: "other" } });
    const describe = await screen.findByRole("region", { name: "Describe the process" });

    fireEvent.click(within(describe).getByRole("button", { name: "Fill in by hand" }));

    const manual = await screen.findByRole("region", { name: "Process" });
    expect(within(manual).queryByRole("note")).toBeNull();
    expect(calls).not.toContain("POST /process-drafts");
  });
});
