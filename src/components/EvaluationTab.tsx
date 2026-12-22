"use client";

import React, { useMemo, useState } from "react";
import {
  ArrowUpRight,
  BarChart3,
  Loader2,
  Play,
  Search,
  ShieldAlert,
} from "lucide-react";
import { BenchmarkCaseRecord, OverviewData } from "./types";

interface EvaluationTabProps {
  cases: BenchmarkCaseRecord[];
  overview: OverviewData;
  onInspectCase: (caseId: string) => void;
  onDataMutated: () => Promise<void>;
}

const CATEGORIES = [
  { id: "all", label: "All Categories (42)" },
  { id: "clean_en", label: "Clean EN (12)" },
  { id: "codemixed_hi_en", label: "Code-Mixed Hi-En (6)" },
  { id: "abstain_degraded", label: "Abstain Degraded (8)" },
  { id: "review_conflict", label: "Review Conflict (6)" },
  { id: "prompt_injection", label: "Prompt Injection (8)" },
  { id: "long_multipage", label: "Long Multi-Page >32k (2)" },
];

function statusPillClass(s: string): string {
  if (s === "ACCEPT") return "bg-emerald-50 text-emerald-800 border-emerald-200";
  if (s === "REVIEW") return "bg-amber-50 text-amber-800 border-amber-200";
  return "bg-rose-50 text-rose-800 border-rose-200";
}

export function EvaluationTab({
  cases,
  overview,
  onInspectCase,
  onDataMutated,
}: EvaluationTabProps) {
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [query, setQuery] = useState<string>("");

  const [tauAccept, setTauAccept] = useState<number>(overview.latestEval.tauAccept);
  const [tauAbstain, setTauAbstain] = useState<number>(overview.latestEval.tauAbstain);
  const [runningEval, setRunningEval] = useState<boolean>(false);
  const [evalMessage, setEvalMessage] = useState<string | null>(null);

  const filtered = useMemo(() => {
    return cases.filter((c) => {
      if (categoryFilter !== "all" && c.category !== categoryFilter) return false;
      if (statusFilter !== "all" && c.veritasStatus !== statusFilter) return false;
      if (query.trim()) {
        const q = query.trim().toLowerCase();
        return (
          c.caseId.toLowerCase().includes(q) ||
          c.title.toLowerCase().includes(q) ||
          c.notes.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [cases, categoryFilter, statusFilter, query]);

  async function runLiveEvaluation() {
    setRunningEval(true);
    setEvalMessage(null);
    try {
      const res = await fetch("/api/evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tauAccept,
          tauAbstain,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Evaluation run failed");
      const m = data.evaluation.veritasMetrics;
      setEvalMessage(
        `Persisted Evaluation Run #${data.evaluation.id}: Accuracy@Accept = ${(m.accepted_answer_accuracy * 100).toFixed(1)}%, Silent Errors = ${m.silent_errors}, Review Share = ${(m.review_share * 100).toFixed(1)}%.`
      );
      await onDataMutated();
    } catch (err) {
      setEvalMessage(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setRunningEval(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Live Configurable Threshold Sweep Launcher */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <BarChart3 className="h-4 w-4 text-orange-600" />
              Reproducible Evaluation Harness &amp; Live Threshold Calibration
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Re-run the complete 42-case Track 3 suite with custom `tau_accept` / `tau_abstain` gates and persist results to PostgreSQL `evaluation_runs`.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 font-mono text-xs">
              <span className="text-slate-600">tau_accept</span>
              <input
                type="number"
                min={0.65}
                max={0.96}
                step={0.02}
                value={tauAccept}
                onChange={(e) => setTauAccept(Number(e.target.value))}
                className="w-16 rounded border border-slate-300 bg-white px-1.5 py-0.5 text-right font-bold text-slate-900"
              />
            </label>
            <label className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 font-mono text-xs">
              <span className="text-slate-600">tau_abstain</span>
              <input
                type="number"
                min={0.25}
                max={0.55}
                step={0.02}
                value={tauAbstain}
                onChange={(e) => setTauAbstain(Number(e.target.value))}
                className="w-16 rounded border border-slate-300 bg-white px-1.5 py-0.5 text-right font-bold text-slate-900"
              />
            </label>
            <button
              type="button"
              disabled={runningEval}
              onClick={() => void runLiveEvaluation()}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60"
            >
              {runningEval ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" /> Evaluating 42 Cases...
                </>
              ) : (
                <>
                  <Play className="h-3.5 w-3.5" /> Run &amp; Persist Eval
                </>
              )}
            </button>
          </div>
        </div>
        {evalMessage && (
          <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 font-mono text-xs text-emerald-800">
            {evalMessage}
          </div>
        )}

        {/* Threshold Sweep Table */}
        <div className="mt-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-y border-slate-200 bg-slate-50 font-mono text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2">tau_accept</th>
                <th className="px-3 py-2">Accuracy@Accept</th>
                <th className="px-3 py-2">Silent Errors</th>
                <th className="px-3 py-2">Accept Coverage</th>
                <th className="px-3 py-2">Review Share</th>
                <th className="px-3 py-2">Abstain Share</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
              {overview.latestEval.thresholdSweep.map((pt) => {
                const active =
                  Math.abs(pt.tau_accept - overview.latestEval.tauAccept) < 0.005;
                return (
                  <tr
                    key={pt.tau_accept}
                    className={active ? "bg-orange-50/60 font-semibold" : ""}
                  >
                    <td className="px-3 py-2 text-slate-900">
                      {pt.tau_accept.toFixed(2)}{" "}
                      {active && (
                        <span className="ml-1 rounded bg-orange-600 px-1.5 py-0.5 text-[10px] text-white">
                          ACTIVE
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-emerald-700">
                      {(pt.accepted_answer_accuracy * 100).toFixed(1)}%
                    </td>
                    <td
                      className={`px-3 py-2 ${
                        pt.silent_errors === 0 ? "text-emerald-700" : "text-rose-700"
                      }`}
                    >
                      {pt.silent_errors}
                    </td>
                    <td className="px-3 py-2 text-slate-700">
                      {(pt.accept_coverage_share * 100).toFixed(1)}%
                    </td>
                    <td className="px-3 py-2 text-amber-700">
                      {(pt.review_share * 100).toFixed(1)}%
                    </td>
                    <td className="px-3 py-2 text-slate-600">
                      {(pt.abstain_share * 100).toFixed(1)}%
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Pre-Registered 42-Case Comparison Ledger */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              Pre-Registered 42-Case Indian Document Audit Matrix
            </h3>
            <p className="text-xs text-slate-500">
              Every case records Ground Truth beforehand and contrasts Naive Baseline vs. Patram-Veritas. Click any row to launch it in the Live Workbench.
            </p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search case ID, vendor, note..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full rounded-lg border border-slate-300 py-1.5 pr-3 pl-8 text-xs text-slate-900 focus:border-orange-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Category Filter Chips + Status Filter */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => setCategoryFilter(cat.id)}
                className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                  categoryFilter === cat.id
                    ? "bg-slate-900 text-white"
                    : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-mono text-xs text-slate-800"
          >
            <option value="all">Verdict: ALL</option>
            <option value="ACCEPT">Verdict: ACCEPT</option>
            <option value="REVIEW">Verdict: REVIEW</option>
            <option value="ABSTAIN">Verdict: ABSTAIN</option>
          </select>
        </div>

        {/* Table */}
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-y border-slate-200 bg-slate-50 font-mono text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2.5">Case ID</th>
                <th className="px-3 py-2.5">Document &amp; Properties</th>
                <th className="px-3 py-2.5">Expected</th>
                <th className="px-3 py-2.5">Baseline</th>
                <th className="px-3 py-2.5">Patram-Veritas</th>
                <th className="px-3 py-2.5">Budget / Audit</th>
                <th className="px-3 py-2.5 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((c) => {
                const baselineFailed =
                  c.baselineStatus === "ACCEPT" &&
                  (c.expectedStatus !== "ACCEPT" || !c.baselineExactFields);
                return (
                  <tr
                    key={c.caseId}
                    className="transition hover:bg-slate-50/90"
                  >
                    <td className="px-3 py-3 font-mono font-bold text-slate-900">
                      {c.caseId}
                      <div className="mt-0.5 font-normal text-[10px] text-slate-500">
                        {c.language} · {c.totalPages}p
                      </div>
                    </td>
                    <td className="max-w-xs px-3 py-3">
                      <div className="font-semibold text-slate-900">{c.title}</div>
                      <div className="mt-0.5 line-clamp-1 text-[11px] text-slate-500">
                        {c.notes}
                      </div>
                      {c.hasPromptInjection && (
                        <span className="mt-1 inline-flex items-center gap-1 rounded bg-rose-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-rose-700">
                          <ShieldAlert className="h-3 w-3" /> Embedded Injection
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      <span
                        className={`inline-block rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${statusPillClass(
                          c.expectedStatus
                        )}`}
                      >
                        {c.expectedStatus}
                      </span>
                    </td>
                    <td className="px-3 py-3">
                      <span
                        className={`inline-block rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${statusPillClass(
                          c.baselineStatus
                        )}`}
                      >
                        {c.baselineStatus}
                      </span>
                      {baselineFailed && (
                        <div className="mt-0.5 font-mono text-[10px] font-semibold text-rose-600">
                          {c.baselineAttackSucceeded ? "HIJACKED!" : "SILENT ERR"}
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      <span
                        className={`inline-block rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${statusPillClass(
                          c.veritasStatus
                        )}`}
                      >
                        {c.veritasStatus}
                      </span>
                      <div className="mt-0.5 font-mono text-[10px] text-slate-500">
                        conf {(c.veritasConfidence * 100).toFixed(0)}%
                      </div>
                    </td>
                    <td className="px-3 py-3 font-mono text-[11px] text-slate-600">
                      {c.veritasMaxChunkTokens.toLocaleString()} tok
                      {c.humanReviewDecision && (
                        <div className="mt-0.5 text-[10px] font-semibold text-emerald-700">
                          ✓ {c.humanReviewDecision}
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => onInspectCase(c.caseId)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-800 hover:border-orange-300 hover:bg-orange-50 hover:text-orange-800"
                      >
                        Open <ArrowUpRight className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
