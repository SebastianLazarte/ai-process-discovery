"use client";

import Link from "next/link";
import { useId, useState } from "react";

import type { components } from "@/lib/api";
import { usePortfolio } from "@/lib/api/queries";
import { analysedProcesses, hours, knownCosts, money, percent } from "@/lib/format";

import { Button } from "./button";
import { TableScroll } from "./data-table";

// RS-113, PDR 004: what is at stake, at the top of Home. The two totals, how complete the
// cost total is, one bar per process from the largest, and the processes not analysed yet.
// Every figure, count and share comes from GET /portfolio; the band prints them and
// computes nothing (hard rule 7). A bar is an SVG whose unit viewBox takes the share the
// API sent as its width, so no length is computed and no inline style is needed (RS-72).

type Portfolio = components["schemas"]["PortfolioRead"];
type Row = components["schemas"]["PortfolioRowOut"];

const UNKNOWN = "Unknown";

export function PortfolioBand() {
  const portfolio = usePortfolio();

  if (portfolio.isError) {
    return (
      <section aria-labelledby="stake-title" className="mb-10 rounded-panel bg-surface p-6">
        <h2 id="stake-title" className="mb-2 text-[17px] font-semibold tracking-tight">
          What is at stake
        </h2>
        <p className="text-sm text-muted">
          The figures of your processes could not be loaded.{" "}
          <Button variant="tertiary" onClick={() => portfolio.refetch()}>
            Try again
          </Button>
        </p>
      </section>
    );
  }
  const data = portfolio.data;
  if (!data || data.rows.length + data.not_analysed.length === 0) return null;

  return (
    <section aria-labelledby="stake-title" className="mb-10 rounded-panel bg-surface p-6">
      <h2 id="stake-title" className="text-[22px] leading-snug font-semibold tracking-tight">
        What is at stake
      </h2>
      <p className="mb-5 text-sm text-ink-soft">
        From the latest analysis of each of your processes.
      </p>
      {data.rows.length > 0 ? (
        <>
          <Totals data={data} />
          <Bars rows={data.rows} />
        </>
      ) : (
        <p className="mb-5 text-sm text-ink-soft">Analyse a process to see what it costs.</p>
      )}
      <NotAnalysed processes={data.not_analysed} />
    </section>
  );
}

function Totals({ data }: { data: Portfolio }) {
  const reason = data.rows.find((row) => row.cost_unknown_reason)?.cost_unknown_reason;
  const completeness = knownCosts(data.known_cost_count, data.analysed_count);
  return (
    <ul aria-label="Totals" className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
      <Total
        term="Monthly hours"
        value={hours(data.monthly_hours)}
        note={analysedProcesses(data.analysed_count)}
      />
      <Total
        term="Monthly cost"
        value={data.monthly_cost === null ? UNKNOWN : money(data.monthly_cost)}
        note={data.monthly_cost === null && reason ? `${completeness}. ${reason}` : completeness}
      />
    </ul>
  );
}

function Total({ term, value, note }: { term: string; value: string; note: string }) {
  return (
    <li className="min-w-0 rounded-card bg-surface-raised px-5 py-[18px]">
      <span className="block text-xs text-muted">{term}</span>
      <span className="block text-[26px] leading-snug font-semibold tracking-[-0.5px] break-words tabular-nums">
        {value}
      </span>
      <span className="block text-xs text-ink-soft">{note}</span>
    </li>
  );
}

function Bars({ rows }: { rows: readonly Row[] }) {
  const [table, setTable] = useState(false);
  const tableId = useId();
  return (
    <div className="mb-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 id="stake-bars-title" className="text-[15px] font-semibold">
          Monthly cost by process
        </h3>
        <Button
          variant="tertiary"
          aria-expanded={table}
          aria-controls={tableId}
          onClick={() => setTable((shown) => !shown)}
        >
          {table ? "Hide the table" : "Show as a table"}
        </Button>
      </div>
      <ul aria-labelledby="stake-bars-title" className="space-y-3">
        {rows.map((row) => (
          <BarRow key={row.process_id} row={row} />
        ))}
      </ul>
      <div id={tableId} className={table ? "mt-4" : "sr-only"}>
        {table ? (
          <TableScroll label="Monthly cost by process, as a table">
            <SameRows rows={rows} />
          </TableScroll>
        ) : (
          <SameRows rows={rows} />
        )}
      </div>
    </div>
  );
}

function BarRow({ row }: { row: Row }) {
  const name = (
    <Link
      href={`/processes/${row.process_id}/analyses/${row.analysis_id}`}
      className="inline-flex min-h-11 items-center font-semibold break-words"
    >
      {row.name}
    </Link>
  );
  if (row.cost_share === null) {
    return (
      <li className="grid gap-x-4 md:grid-cols-[minmax(0,16rem)_minmax(0,1fr)] md:items-center">
        {name}
        <span className="flex flex-wrap items-center gap-x-3 text-sm text-ink-soft">
          <span>
            {UNKNOWN}: {row.cost_unknown_reason ?? "no share of the known cost"}
          </span>
          {row.cost_unknown_reason && (
            <Link
              href={`/processes/${row.process_id}#settings-title`}
              className="inline-flex min-h-11 items-center"
            >
              Set it<span className="sr-only">: the hourly cost of {row.name}</span>
            </Link>
          )}
        </span>
      </li>
    );
  }
  return (
    <li className="grid gap-x-4 md:grid-cols-[minmax(0,16rem)_minmax(0,1fr)] md:items-center">
      {name}
      <span className="flex items-center gap-3">
        <svg
          aria-hidden="true"
          viewBox="0 0 1 1"
          preserveAspectRatio="none"
          className="h-3 min-w-0 flex-1 rounded-chip bg-surface-raised"
        >
          <rect
            data-share=""
            x="0"
            y="0"
            height="1"
            width={row.cost_share}
            className="fill-accent"
          />
        </svg>
        <span className="w-24 text-right text-sm tabular-nums">{money(row.monthly_cost)}</span>
        <span className="w-12 text-right text-sm text-ink-soft tabular-nums">
          {percent(row.cost_share, 1)}
        </span>
      </span>
    </li>
  );
}

const HEAD =
  "border-b border-line px-2.5 py-2.5 text-[10px] font-medium tracking-[1px] whitespace-nowrap text-table-head uppercase";
const CELL = "border-b border-line-soft px-2.5 py-3 align-top";

function SameRows({ rows }: { rows: readonly Row[] }) {
  return (
    <table
      aria-label="Monthly cost by process, as a table"
      className="w-full border-collapse text-[13px]"
    >
      <thead>
        <tr>
          <th scope="col" className={`${HEAD} text-left`}>
            Process
          </th>
          <th scope="col" className={`${HEAD} text-right`}>
            Monthly hours
          </th>
          <th scope="col" className={`${HEAD} text-right`}>
            Monthly cost
          </th>
          <th scope="col" className={`${HEAD} text-right`}>
            Share of the known cost
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.process_id}>
            <td className={CELL}>{row.name}</td>
            <td className={`${CELL} text-right tabular-nums`}>{hours(row.monthly_hours)}</td>
            <td className={`${CELL} text-right tabular-nums`}>
              {row.monthly_cost === null
                ? `${UNKNOWN}: ${row.cost_unknown_reason ?? ""}`
                : money(row.monthly_cost)}
            </td>
            <td className={`${CELL} text-right tabular-nums`}>
              {row.cost_share === null ? "No share" : percent(row.cost_share, 1)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function NotAnalysed({ processes }: { processes: Portfolio["not_analysed"] }) {
  if (processes.length === 0) return null;
  return (
    <div>
      <h3 id="stake-waiting-title" className="mb-2 text-[15px] font-semibold">
        Not analysed yet
      </h3>
      <ul aria-labelledby="stake-waiting-title" className="flex flex-wrap gap-x-6 gap-y-1">
        {processes.map((process) => (
          <li key={process.process_id} className="flex items-center gap-3 text-sm">
            <span>{process.name}</span>
            <Link
              href={`/processes/${process.process_id}/analyse`}
              className="inline-flex min-h-11 items-center"
            >
              Analyse<span className="sr-only">: {process.name}</span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
