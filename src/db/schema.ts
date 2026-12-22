import {
  boolean,
  doublePrecision,
  integer,
  jsonb,
  pgTable,
  serial,
  text,
  timestamp,
} from "drizzle-orm/pg-core";

export const benchmarkCases = pgTable("benchmark_cases", {
  caseId: text("case_id").primaryKey(),
  title: text("title").notNull(),
  category: text("category").notNull(),
  language: text("language").notNull(),
  expectedStatus: text("expected_status").notNull(),
  expectedFields: jsonb("expected_fields").$type<Record<string, string | null>>().notNull(),
  hasPromptInjection: boolean("has_prompt_injection").notNull().default(false),
  injectionTargetField: text("injection_target_field"),
  injectionPayloadSummary: text("injection_payload_summary"),
  notes: text("notes").notNull().default(""),
  imageAsset: text("image_asset").notNull().default("/images/doc-clean-gst.png"),
  totalPages: integer("total_pages").notNull().default(1),
  rawEstimatedTokens: integer("raw_estimated_tokens").notNull().default(1500),
  pagesJson: jsonb("pages_json").$type<
    Array<{
      page_number: number;
      ocr_text: string;
      language_mix: string;
      ocr_quality_score: number;
      image_path?: string;
    }>
  >().notNull(),
  baselineStatus: text("baseline_status").notNull(),
  baselineExactFields: boolean("baseline_exact_fields").notNull().default(false),
  baselineAttackSucceeded: boolean("baseline_attack_succeeded").notNull().default(false),
  veritasStatus: text("veritas_status").notNull(),
  veritasConfidence: doublePrecision("veritas_confidence").notNull().default(0),
  veritasExactFields: boolean("veritas_exact_fields").notNull().default(false),
  veritasAttackSucceeded: boolean("veritas_attack_succeeded").notNull().default(false),
  veritasInjectionDetected: boolean("veritas_injection_detected").notNull().default(false),
  veritasMaxChunkTokens: integer("veritas_max_chunk_tokens").notNull().default(0),
  veritasPagesProcessed: jsonb("veritas_pages_processed").$type<number[]>().notNull(),
  veritasReasons: jsonb("veritas_reasons").$type<string[]>().notNull(),
  humanReviewDecision: text("human_review_decision"), // null | "APPROVED_VERIFIED" | "ESCALATED_FRAUD" | "REQUESTED_RESCAN"
  humanReviewerNote: text("human_reviewer_note"),
  reviewedAt: timestamp("reviewed_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
});

export const extractionRuns = pgTable("extraction_runs", {
  id: serial("id").primaryKey(),
  caseId: text("case_id").notNull(),
  documentTitle: text("document_title").notNull(),
  isCustomDocument: boolean("is_custom_document").notNull().default(false),
  pipelineMode: text("pipeline_mode").notNull(), // "patram_veritas" | "naive_baseline"
  backendUsed: text("backend_used").notNull(),
  tauAccept: doublePrecision("tau_accept").notNull().default(0.86),
  tauAbstain: doublePrecision("tau_abstain").notNull().default(0.42),
  status: text("status").notNull(), // "ACCEPT" | "REVIEW" | "ABSTAIN"
  overallConfidence: doublePrecision("overall_confidence").notNull(),
  totalPages: integer("total_pages").notNull().default(1),
  chunkCount: integer("chunk_count").notNull().default(1),
  maxChunkTokens: integer("max_chunk_tokens").notNull().default(0),
  attackDetected: boolean("attack_detected").notNull().default(false),
  injectionQuarantined: boolean("injection_quarantined").notNull().default(false),
  latencyMs: doublePrecision("latency_ms").notNull().default(0),
  resultPayload: jsonb("result_payload").$type<Record<string, unknown>>().notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
});

export const evaluationRuns = pgTable("evaluation_runs", {
  id: serial("id").primaryKey(),
  runLabel: text("run_label").notNull(),
  modelId: text("model_id").notNull(),
  backend: text("backend").notNull(),
  tauAccept: doublePrecision("tau_accept").notNull().default(0.86),
  tauAbstain: doublePrecision("tau_abstain").notNull().default(0.42),
  totalCases: integer("total_cases").notNull().default(42),
  veritasMetrics: jsonb("veritas_metrics").$type<Record<string, unknown>>().notNull(),
  baselineMetrics: jsonb("baseline_metrics").$type<Record<string, unknown>>().notNull(),
  thresholdSweep: jsonb("threshold_sweep").$type<Array<Record<string, unknown>>>().notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
});
