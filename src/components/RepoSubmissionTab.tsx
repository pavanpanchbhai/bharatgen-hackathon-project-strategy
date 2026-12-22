"use client";

import React, { useEffect, useState } from "react";
import {
  Check,
  CheckSquare,
  Code2,
  Copy,
  FileCode2,
  FileText,
  Terminal,
  Video,
} from "lucide-react";

interface RepoFileMeta {
  path: string;
  group: string;
  language: string;
  summary: string;
}

const QUICK_SUBMISSION_DOCS = [
  { path: "docs/SUBMISSION_WRITEUP.md", label: "Write-Up (≤2p)", icon: FileText },
  { path: "docs/DEMO_SCRIPT.md", label: "Demo Script (≤3m)", icon: Video },
  { path: "docs/REQUIREMENTS_CHECKLIST.md", label: "Track 3 Checklist", icon: CheckSquare },
  { path: "docs/COMMANDS.md", label: "Copy-Paste Commands", icon: Terminal },
  { path: "evaluation/results/RESULTS.md", label: "Live Eval Results", icon: Code2 },
];

export function RepoSubmissionTab() {
  const [files, setFiles] = useState<RepoFileMeta[]>([]);
  const [selectedPath, setSelectedPath] = useState<string>("docs/SUBMISSION_WRITEUP.md");
  const [content, setContent] = useState<string>("");
  const [loadingFile, setLoadingFile] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);

  useEffect(() => {
    fetch("/api/repo")
      .then((r) => r.json())
      .then((d) => {
        if (Array.isArray(d.files)) setFiles(d.files);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedPath) return;
    setLoadingFile(true);
    fetch(`/api/repo?file=${encodeURIComponent(selectedPath)}`)
      .then((r) => r.json())
      .then((d) => {
        setContent(d.content || "");
      })
      .finally(() => setLoadingFile(false));
  }, [selectedPath]);

  const grouped = files.reduce<Record<string, RepoFileMeta[]>>((acc, item) => {
    if (!acc[item.group]) acc[item.group] = [];
    acc[item.group].push(item);
    return acc;
  }, {});

  async function handleCopy() {
    if (!content) return;
    await navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <div className="space-y-6">
      {/* Quick Submission Artifact Bar */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Complete Clone-and-Run Hackathon Repository &amp; Submission Artifacts
            </h2>
            <p className="text-xs text-slate-500">
              Every file below is read live from disk — zero mock previews. Inspect the Python pipeline, Dockerfile, Makefile, tests, ≤2-page write-up, and ≤3-minute demo script.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {QUICK_SUBMISSION_DOCS.map((doc) => {
              const Icon = doc.icon;
              const active = selectedPath === doc.path;
              return (
                <button
                  key={doc.path}
                  type="button"
                  onClick={() => setSelectedPath(doc.path)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                    active
                      ? "border-orange-500 bg-orange-50 text-orange-900"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {doc.label}
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* Split Repository Explorer */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Tree Sidebar */}
        <aside className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs lg:col-span-4">
          <h3 className="mb-3 font-mono text-xs font-bold uppercase tracking-wider text-slate-500">
            Repository File Tree ({files.length} files)
          </h3>
          <div className="max-h-[680px] space-y-4 overflow-y-auto pr-1">
            {Object.entries(grouped).map(([groupName, groupFiles]) => (
              <div key={groupName}>
                <div className="mb-1.5 px-2 font-mono text-[10px] font-bold uppercase tracking-wider text-orange-700">
                  {groupName}
                </div>
                <div className="space-y-1">
                  {groupFiles.map((f) => {
                    const active = selectedPath === f.path;
                    return (
                      <button
                        key={f.path}
                        type="button"
                        onClick={() => setSelectedPath(f.path)}
                        className={`flex w-full flex-col rounded-lg px-2.5 py-2 text-left transition ${
                          active
                            ? "bg-slate-900 text-white"
                            : "text-slate-700 hover:bg-slate-100"
                        }`}
                      >
                        <span className="flex items-center gap-1.5 font-mono text-xs font-semibold">
                          <FileCode2 className="h-3.5 w-3.5 shrink-0 opacity-75" />
                          <span className="truncate">{f.path}</span>
                        </span>
                        <span
                          className={`mt-0.5 line-clamp-1 text-[11px] ${
                            active ? "text-slate-300" : "text-slate-500"
                          }`}
                        >
                          {f.summary}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </aside>

        {/* File Viewer */}
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-slate-950 text-slate-100 shadow-xs lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900 px-4 py-3">
            <div className="flex items-center gap-2 font-mono text-xs">
              <span className="h-2.5 w-2.5 rounded-full bg-orange-500" />
              <span className="font-semibold text-white">{selectedPath}</span>
            </div>
            <button
              type="button"
              onClick={() => void handleCopy()}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 font-mono text-xs text-slate-200 transition hover:bg-slate-700"
            >
              {copied ? (
                <>
                  <Check className="h-3.5 w-3.5 text-emerald-400" /> Copied
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" /> Copy File
                </>
              )}
            </button>
          </div>
          <div className="max-h-[680px] overflow-auto p-5">
            {loadingFile ? (
              <div className="font-mono text-xs text-slate-400">
                Reading {selectedPath} from repository...
              </div>
            ) : (
              <pre className="whitespace-pre-wrap break-words font-mono text-xs leading-relaxed text-slate-200">
                {content}
              </pre>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
