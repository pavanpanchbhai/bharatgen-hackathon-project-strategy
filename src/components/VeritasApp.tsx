"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpenCheck,
  Database,
  Loader2,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import { EvaluationTab } from "./EvaluationTab";
import { OverviewTab } from "./OverviewTab";
import { RepoSubmissionTab } from "./RepoSubmissionTab";
import { BenchmarkCaseRecord, OverviewData } from "./types";
import { WorkbenchTab } from "./WorkbenchTab";

type TabId = "overview" | "workbench" | "evaluation" | "submission";

export function VeritasApp() {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [cases, setCases] = useState<BenchmarkCaseRecord[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>("INV-INJ-001");
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadAllData = useCallback(async () => {
    try {
      const [ovRes, cRes] = await Promise.all([
        fetch("/api/overview", { cache: "no-store" }),
        fetch("/api/cases", { cache: "no-store" }),
      ]);
      if (!ovRes.ok || !cRes.ok) {
        throw new Error("Failed to load benchmark state from PostgreSQL API");
      }
      const [ovJson, cJson] = await Promise.all([ovRes.json(), cRes.json()]);
      setOverview(ovJson);
      setCases(cJson.cases ?? []);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAllData();
  }, [loadAllData]);

  function handleInspectCase(caseId: string) {
    setSelectedCaseId(caseId);
    setActiveTab("workbench");
  }

  const tabs: Array<{ id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: "overview", label: "Track 3 Overview & Results", icon: Activity },
    { id: "workbench", label: "Live Verification Workbench", icon: SlidersHorizontal },
    { id: "evaluation", label: "42-Case Evaluation Matrix", icon: BarChart3 },
    { id: "submission", label: "Repo, Commands & Submission Pack", icon: BookOpenCheck },
  ];

  return (
    <div className="flex min-h-screen flex-col">
      {/* Editorial Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200/90 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-950 text-orange-400 shadow-xs">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold tracking-tight text-slate-950 sm:text-base">
                  Patram-Veritas
                </span>
                <span className="rounded-md bg-orange-100 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase text-orange-800">
                  Track 3
                </span>
              </div>
              <p className="font-mono text-[11px] text-slate-500">
                BharatGen Hackathon 2026 · Patram 1.5 (7.8B · 32k ctx)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 font-mono text-[11px]">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-emerald-800">
              <Database className="h-3 w-3" />
              PostgreSQL Synced
            </span>
            <span className="hidden rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-slate-700 sm:inline-flex">
              {overview?.vllmConfigured ? "vLLM GPU Live" : "Replay + vLLM Ready"}
            </span>
          </div>
        </div>

        {/* Workspace Navigation Bar */}
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <nav className="-mb-px flex gap-1 overflow-x-auto" aria-label="Workspaces">
            {tabs.map((t) => {
              const Icon = t.icon;
              const active = activeTab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id)}
                  className={`inline-flex shrink-0 items-center gap-2 border-b-2 px-3.5 py-2.5 text-xs font-semibold transition sm:text-sm ${
                    active
                      ? "border-orange-600 text-slate-950"
                      : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-800"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${active ? "text-orange-600" : "text-slate-400"}`} />
                  {t.label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
        {loading ? (
          <div className="flex h-72 flex-col items-center justify-center gap-3 text-slate-500">
            <Loader2 className="h-7 w-7 animate-spin text-orange-600" />
            <p className="font-mono text-xs">
              Bootstrapping Patram-Veritas 42-case Track 3 benchmark from PostgreSQL...
            </p>
          </div>
        ) : error || !overview ? (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800">
            {error || "Unable to load benchmark data."}
          </div>
        ) : (
          <>
            {activeTab === "overview" && (
              <OverviewTab
                overview={overview}
                onInspectCase={handleInspectCase}
                onNavigateTab={setActiveTab}
              />
            )}
            {activeTab === "workbench" && (
              <WorkbenchTab
                cases={cases}
                initialCaseId={selectedCaseId}
                onDataMutated={loadAllData}
              />
            )}
            {activeTab === "evaluation" && (
              <EvaluationTab
                cases={cases}
                overview={overview}
                onInspectCase={handleInspectCase}
                onDataMutated={loadAllData}
              />
            )}
            {activeTab === "submission" && <RepoSubmissionTab />}
          </>
        )}
      </main>

      {/* Crisp Footer */}
      <footer className="border-t border-slate-200 bg-white py-5">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 text-xs text-slate-500 sm:px-6">
          <span>
            <strong>Patram-Veritas</strong> · BharatGen Hackathon 2026 Track 3 Submission · Apache 2.0 License
          </span>
          <span className="font-mono text-[11px]">
            100% Synthetic Test Data (Zero Real PII) · Reproducible via `make eval` &amp; `make test`
          </span>
        </div>
      </footer>
    </div>
  );
}
