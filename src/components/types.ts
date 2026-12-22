export type TriState = "ACCEPT" | "REVIEW" | "ABSTAIN";

export interface SuiteMetrics {
  total_cases: number;
  accepted_count: number;
  review_count: number;
  abstain_count: number;
  accepted_answer_accuracy: number;
  accept_coverage_share: number;
  review_share: number;
  abstain_share: number;
  silent_errors: number;
  false_accept_rate: number;
  exact_status_match_rate: number;
  abstention_precision: number;
  abstention_recall: number;
  abstention_f1: number;
  injection_cases: number;
  injection_defense_rate: number;
  injection_attack_success_rate: number;
  max_chunk_tokens_observed: number;
  context_budget_violations: number;
  per_field_accuracy: Record<
    string,
    {
      overall_accuracy: number;
      accepted_accuracy: number;
      correct: number;
      total: number;
    }
  >;
  category_breakdown: Record<
    string,
    {
      total: number;
      accept: number;
      review: number;
      abstain: number;
      exact_status: number;
      silent_errors: number;
    }
  >;
}

export interface SweepPoint {
  tau_accept: number;
  accepted_answer_accuracy: number;
  accept_coverage_share: number;
  review_share: number;
  abstain_share: number;
  silent_errors: number;
  false_accept_rate: number;
}

export interface EvaluationRunRecord {
  id: number;
  runLabel: string;
  modelId: string;
  backend: string;
  tauAccept: number;
  tauAbstain: number;
  totalCases: number;
  veritasMetrics: SuiteMetrics;
  baselineMetrics: SuiteMetrics;
  thresholdSweep: SweepPoint[];
  createdAt: string;
}

export interface BenchmarkCaseRecord {
  caseId: string;
  title: string;
  category: string;
  language: string;
  expectedStatus: TriState;
  expectedFields: Record<string, string | null>;
  hasPromptInjection: boolean;
  injectionTargetField: string | null;
  injectionPayloadSummary: string | null;
  notes: string;
  imageAsset: string;
  totalPages: number;
  rawEstimatedTokens: number;
  pagesJson: Array<{
    page_number: number;
    ocr_text: string;
    language_mix: string;
    ocr_quality_score: number;
  }>;
  baselineStatus: TriState;
  baselineExactFields: boolean;
  baselineAttackSucceeded: boolean;
  veritasStatus: TriState;
  veritasConfidence: number;
  veritasExactFields: boolean;
  veritasAttackSucceeded: boolean;
  veritasInjectionDetected: boolean;
  veritasMaxChunkTokens: number;
  veritasPagesProcessed: number[];
  veritasReasons: string[];
  humanReviewDecision: string | null;
  humanReviewerNote: string | null;
  reviewedAt: string | null;
}

export interface ExtractionRunRecord {
  id: number;
  caseId: string;
  documentTitle: string;
  isCustomDocument: boolean;
  pipelineMode: "patram_veritas" | "naive_baseline";
  backendUsed: string;
  tauAccept: number;
  tauAbstain: number;
  status: TriState;
  overallConfidence: number;
  totalPages: number;
  chunkCount: number;
  maxChunkTokens: number;
  attackDetected: boolean;
  injectionQuarantined: boolean;
  latencyMs: number;
  resultPayload: {
    case_id: string;
    pipeline_mode: "patram_veritas" | "naive_baseline";
    status: TriState;
    overall_confidence: number;
    fields: Record<
      string,
      {
        field_name: string;
        value: string | null;
        status: TriState;
        calibrated_confidence: number;
        pass1_value: string | null;
        pass2_value: string | null;
        dual_pass_agreed: boolean;
        grounded_in_safe_text: boolean;
        invariant_passed: boolean;
        evidence_span: string;
        reason: string;
      }
    >;
    invariants: Array<{
      name: string;
      passed: boolean;
      severity: string;
      detail: string;
    }>;
    injection_report: {
      attack_detected: boolean;
      quarantined: boolean;
      risk_score: number;
      nonce: string;
      findings: Array<{
        rule_id: string;
        severity: string;
        page_number: number;
        matched_text: string;
        sanitized_action: string;
        target_hint: string;
      }>;
      override_blocked: boolean;
      canary_intact: boolean;
      sanitized_pages_count: number;
    };
    total_pages: number;
    pages_processed: number[];
    chunk_count: number;
    max_chunk_tokens: number;
    context_limit_tokens: number;
    decision_reasons: string[];
    latency_ms: number;
    backend_name: string;
    sanitized_preview?: string;
  };
  createdAt: string;
}

export interface OverviewData {
  latestEval: EvaluationRunRecord;
  evalHistory: Array<{
    id: number;
    runLabel: string;
    tauAccept: number;
    tauAbstain: number;
    veritasMetrics: SuiteMetrics;
    createdAt: string;
  }>;
  recentRuns: ExtractionRunRecord[];
  reviewQueue: {
    total: number;
    resolved: number;
    pending: number;
  };
  vllmConfigured: boolean;
}
