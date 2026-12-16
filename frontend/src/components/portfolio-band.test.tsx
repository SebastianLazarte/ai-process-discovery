// RS-113: what is at stake, at the top of Home (PDR 004). Every figure is printed as the
// API sends it; the band computes nothing.
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { fakeApi } from "@/test/fake-api";
import { emptyPortfolio, portfolio, portfolioRow } from "@/test/fixtures";
import { push, renderWithProviders } from "@/test/render";

import { AppShell } from "./app-shell";
import { HomeView } from "./home-view";
import { PortfolioBand } from "./portfolio-band";

vi.mock("next/navigation", async () => ({
  useRouter: () => ({ push }),
  usePathname: () => "/",
}));

const META = { version: "2.5.0", public_demo: false, process_drafts_enabled: false };

function home(body: unknown, status = 200) {
  return fakeApi({
    "GET /meta": { body: META },
    "GET /demo-processes": { body: [] },
    "GET /processes": { body: [] },
    "GET /portfolio": { status, body },
  });
}

async function band() {
  return screen.findByRole("region", { name: "What is at stake" });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("RS-113.1: the band on Home", () => {
  it("comes before the ways to start when the browser has a process", async () => {
    home(portfolio());
    renderWithProviders(<HomeView />);

    const stake = await band();
    const start = screen.getByRole("list", { name: "Ways to start" });
    expect(stake.compareDocumentPosition(start) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows when the only process is not analysed yet", async () => {
    home(portfolio({ analysed_count: 0, known_cost_count: 0, rows: [], monthly_cost: null }));
    renderWithProviders(<HomeView />);

    expect(within(await band()).getByText("Analyse a process to see what it costs.")).toBeDefined();
  });

  it("does not show when the browser has no process", async () => {
    const calls = home(emptyPortfolio());
    renderWithProviders(<HomeView />);

    await waitFor(() => expect(calls).toContain("GET /portfolio"));
    await screen.findByRole("list", { name: "Ways to start" });
    expect(screen.queryByRole("region", { name: "What is at stake" })).toBeNull();
  });
});

describe("RS-113.2: a partial cost total", () => {
  it("reads with its count, as the API returns them", async () => {
    home(portfolio());
    renderWithProviders(<PortfolioBand />);

    const totals = within(await band()).getByRole("list", { name: "Totals" });
    expect(totals.textContent).toContain("Monthly hours238.50 h3 analysed processes");
    expect(totals.textContent).toContain("Monthly cost9,060.002 of 3 processes with a known cost");
  });

  it("reads Unknown with its reason when no cost is known", async () => {
    home(
      portfolio({
        monthly_cost: null,
        analysed_count: 1,
        known_cost_count: 0,
        rows: [
          portfolioRow({
            monthly_cost: null,
            cost_share: null,
            cost_unknown_reason: "Hourly cost not set",
          }),
        ],
      }),
    );
    renderWithProviders(<PortfolioBand />);

    const totals = within(await band()).getByRole("list", { name: "Totals" });
    expect(totals.textContent).toContain(
      "Monthly costUnknown0 of 1 process with a known cost. Hourly cost not set",
    );
  });
});

describe("RS-113.3: a process with an unknown cost", () => {
  it("reads Unknown with its reason, links to the process settings and has no bar", async () => {
    home(portfolio());
    renderWithProviders(<PortfolioBand />);

    const rows = within(await band()).getByRole("list", { name: "Monthly cost by process" });
    const unknown = within(rows).getAllByRole("listitem")[2]!;
    expect(unknown.textContent).toContain("Unknown: Hourly cost not set");
    expect(
      within(unknown)
        .getByRole("link", { name: "Set it: the hourly cost of Zoning design and quote" })
        .getAttribute("href"),
    ).toBe("/processes/c1111111-1111-4111-8111-111111111111#settings-title");
    expect(unknown.querySelector("svg")).toBeNull();
  });
});

describe("RS-113.4: processes not analysed yet", () => {
  it("are listed apart, each with a link to Analyse", async () => {
    home(portfolio());
    renderWithProviders(<PortfolioBand />);

    const apart = within(await band()).getByRole("list", { name: "Not analysed yet" });
    const link = within(apart).getByRole("link", { name: "Analyse: Supplier onboarding" });
    expect(link.getAttribute("href")).toBe(
      "/processes/d1111111-1111-4111-8111-111111111111/analyse",
    );
    const rows = screen.getByRole("list", { name: "Monthly cost by process" });
    expect(rows.textContent).not.toContain("Supplier onboarding");
  });
});

describe("RS-113.5: the bars and their table", () => {
  it("draws each bar from the share the API sent, largest first", async () => {
    home(portfolio());
    renderWithProviders(<PortfolioBand />);

    const rows = within(await band()).getByRole("list", { name: "Monthly cost by process" });
    const items = within(rows).getAllByRole("listitem");
    expect(
      items.map((item) => item.querySelector("rect[data-share]")?.getAttribute("width")),
    ).toEqual(["0.6181", "0.3819", undefined]);
    expect(items[0]!.textContent).toContain("5,600.0061.8%");
    expect(items[0]!.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
  });

  it("links each name to its latest analysis", async () => {
    home(portfolio());
    renderWithProviders(<PortfolioBand />);

    const link = await screen.findByRole("link", { name: "Warranty claims from installers" });
    expect(link.getAttribute("href")).toBe(
      "/processes/a1111111-1111-4111-8111-111111111111/analyses/a6666666-6666-4666-8666-666666666666",
    );
  });

  it("keeps a table with the same rows for screen readers", async () => {
    home(portfolio());
    renderWithProviders(<PortfolioBand />);

    const table = await screen.findByRole("table", { name: "Monthly cost by process, as a table" });
    expect(table.closest(".sr-only")).not.toBeNull();
    const cells = within(table)
      .getAllByRole("row")
      .map((row) =>
        within(row)
          .queryAllByRole("cell")
          .map((cell) => cell.textContent),
      );
    expect(cells.slice(1)).toEqual([
      ["Warranty claims from installers", "112.00 h", "5,600.00", "61.8%"],
      ["Order intake from distributors", "86.50 h", "3,460.00", "38.2%"],
      ["Zoning design and quote", "40.00 h", "Unknown: Hourly cost not set", "No share"],
    ]);
  });

  it("shows the table on demand", async () => {
    home(portfolio());
    renderWithProviders(<PortfolioBand />);

    const toggle = await screen.findByRole("button", { name: "Show as a table" });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(toggle);

    const table = screen.getByRole("table", { name: "Monthly cost by process, as a table" });
    expect(table.closest(".sr-only")).toBeNull();
    expect(
      screen.getByRole("button", { name: "Hide the table" }).getAttribute("aria-expanded"),
    ).toBe("true");
  });
});

describe("the band when the API fails", () => {
  it("says so with a way to try again", async () => {
    let fail = true;
    fakeApi({
      "GET /portfolio": () =>
        fail ? { status: 500, body: { detail: "down" } } : { body: portfolio() },
    });
    renderWithProviders(<PortfolioBand />);

    const retry = await screen.findByRole("button", { name: "Try again" });
    fail = false;
    fireEvent.click(retry);
    expect(await screen.findByRole("list", { name: "Totals" })).toBeDefined();
  });
});

describe("RS-113.7: the public demo banner", () => {
  it("says anything entered is visible to anyone with its link", async () => {
    fakeApi({
      "GET /meta": { body: { ...META, public_demo: true } },
      "GET /processes": { body: [] },
    });
    renderWithProviders(<AppShell>page</AppShell>);

    const banner = await screen.findByRole("note");
    expect(banner.textContent).toContain("visible to anyone with its link");
  });
});
