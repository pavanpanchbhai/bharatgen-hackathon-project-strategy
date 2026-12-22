import fs from "fs";
import path from "path";
import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const ALLOWED_REPO_FILES: Array<{
  path: string;
  group: string;
  language: string;
  summary: string;
}> = [
  { path: "README.md", group: "Submission & Docs", language: "markdown", summary: "Winning strategy, file tree, verified benchmarks & quickstart" },
  { path: "docs/SUBMISSION_WRITEUP.md", group: "Submission & Docs", language: "markdown", summary: "<= 2-page BharatGen Track 3 technical submission write-up" },
  { path: "docs/DEMO_SCRIPT.md", group: "Submission & Docs", language: "markdown", summary: "<= 3-minute timestamped demo video script" },
  { path: "docs/REQUIREMENTS_CHECKLIST.md", group: "Submission & Docs", language: "markdown", summary: "Rule-by-rule BharatGen Track 3 compliance matrix" },
  { path: "docs/COMMANDS.md", group: "Submission & Docs", language: "markdown", summary: "Copy-paste commands: venv, HF download, vLLM, eval, tests, Docker" },
  { path: "configs/patram_veritas.yaml", group: "Config & Ops", language: "yaml", summary: "Model, 32,768-token budget, tau thresholds & injection rules" },
  { path: "Dockerfile", group: "Config & Ops", language: "dockerfile", summary: "Reproducible Track 3 evaluation container" },
  { path: "Makefile", group: "Config & Ops", language: "makefile", summary: "One-command eval, test, sample & Docker targets" },
  { path: "pyproject.toml", group: "Config & Ops", language: "toml", summary: "PEP 621 package metadata & pytest/mypy settings" },
  { path: "requirements.txt", group: "Config & Ops", language: "text", summary: "Pinned Patram 1.5 BF16 (torch 2.10, transformers 4.57.6) & CPU deps" },
  { path: "LICENSE", group: "Config & Ops", language: "text", summary: "Apache 2.0 open-source license" },
  { path: "src/patram_veritas/config.py", group: "Python Pipeline (src/patram_veritas)", language: "python", summary: "Typed YAML + environment variable configuration loader" },
  { path: "src/patram_veritas/schemas.py", group: "Python Pipeline (src/patram_veritas)", language: "python", summary: "Typed dataclasses & TriStateStatus enum" },
  { path: "src/patram_veritas/chunker.py", group: "Python Pipeline (src/patram_veritas)", language: "python", summary: "32,768-token context budget planner & salience page retriever" },
  { path: "src/patram_veritas/injection_defense.py", group: "Python Pipeline (src/patram_veritas)", language: "python", summary: "3-layer indirect prompt-injection defense (10 rules + nonce + grounding)" },
  { path: "src/patram_veritas/inference.py", group: "Python Pipeline (src/patram_veritas)", language: "python", summary: "Patram 1.5 Transformers BF16 + vLLM + deterministic replay backends" },
  { path: "src/patram_veritas/verifier.py", group: "Python Pipeline (src/patram_veritas)", language: "python", summary: "Indian GSTIN Mod-36 checksum, GST math & Tri-State Decision Gate" },
  { path: "src/patram_veritas/pipeline.py", group: "Python Pipeline (src/patram_veritas)", language: "python", summary: "PatramVeritasPipeline, NaiveBaselinePipeline & CLI" },
  { path: "data/generate_dataset.py", group: "Data, Evaluation & Tests", language: "python", summary: "42-case pre-registered synthetic Indian invoice benchmark generator" },
  { path: "evaluation/metrics.py", group: "Data, Evaluation & Tests", language: "python", summary: "Accuracy@Accept, FAR, Abstention F1, ASR & per-field accuracy" },
  { path: "evaluation/run_eval.py", group: "Data, Evaluation & Tests", language: "python", summary: "Single-command reproducible evaluation harness + tau sweep" },
  { path: "evaluation/results/RESULTS.md", group: "Data, Evaluation & Tests", language: "markdown", summary: "Latest generated evaluation Markdown tables" },
  { path: "tests/test_pipeline.py", group: "Data, Evaluation & Tests", language: "python", summary: "13 unit & integration tests (unittest / pytest)" },
];

export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const requestedPath = searchParams.get("file");

    if (!requestedPath) {
      return NextResponse.json({ files: ALLOWED_REPO_FILES });
    }

    const meta = ALLOWED_REPO_FILES.find((f) => f.path === requestedPath);
    if (!meta) {
      return NextResponse.json(
        { error: "File not in curated repository allowlist" },
        { status: 404 }
      );
    }

    const fullPath = path.join(process.cwd(), meta.path);
    if (!fs.existsSync(fullPath)) {
      return NextResponse.json(
        { error: "File not found on disk" },
        { status: 404 }
      );
    }

    const content = fs.readFileSync(fullPath, "utf-8");
    return NextResponse.json({ file: meta, content });
  } catch (error) {
    console.error("GET /api/repo error:", error);
    return NextResponse.json(
      { error: "Failed to read repository artifact" },
      { status: 500 }
    );
  }
}
