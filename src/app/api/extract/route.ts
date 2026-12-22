import { eq } from "drizzle-orm";
import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { db } from "@/db";
import { benchmarkCases, extractionRuns } from "@/db/schema";
import { ensureDatabaseSeeded } from "@/db/seed";
import { PageInputTS, runVeritasEngine } from "@/lib/veritas-engine";

export const dynamic = "force-dynamic";

const ExtractRequestSchema = z.object({
  caseId: z.string().optional(),
  customTitle: z.string().max(160).optional(),
  customText: z.string().max(50000).optional(),
  customOcrQuality: z.number().min(0.1).max(1.0).optional(),
  pipelineMode: z.enum(["patram_veritas", "naive_baseline"]).default("patram_veritas"),
  tauAccept: z.number().min(0.5).max(0.99).default(0.86),
  tauAbstain: z.number().min(0.1).max(0.6).default(0.42),
  appendInjection: z.string().max(600).optional(),
});

export async function POST(request: NextRequest) {
  try {
    await ensureDatabaseSeeded();
    const json = await request.json();
    const parsed = ExtractRequestSchema.safeParse(json);
    if (!parsed.success) {
      return NextResponse.json(
        { error: "Invalid extraction payload", details: parsed.error.flatten() },
        { status: 400 }
      );
    }

    const {
      caseId,
      customTitle,
      customText,
      customOcrQuality,
      pipelineMode,
      tauAccept,
      tauAbstain,
      appendInjection,
    } = parsed.data;

    let pages: PageInputTS[] = [];
    let resolvedCaseId = caseId || `CUSTOM-${Date.now().toString().slice(-6)}`;
    let title = customTitle || "Custom Document Inspection";
    let isCustom = Boolean(customText && customText.trim().length > 0);

    if (!isCustom && caseId) {
      const [found] = await db
        .select()
        .from(benchmarkCases)
        .where(eq(benchmarkCases.caseId, caseId))
        .limit(1);

      if (!found) {
        return NextResponse.json(
          { error: `Benchmark case '${caseId}' not found` },
          { status: 404 }
        );
      }
      pages = found.pagesJson.map((p) => ({ ...p }));
      title = found.title;
      resolvedCaseId = found.caseId;
    } else if (customText && customText.trim().length > 0) {
      pages = [
        {
          page_number: 1,
          ocr_text: customText,
          language_mix: /[\u0900-\u097F]/.test(customText) ? "hi-en" : "en",
          ocr_quality_score: customOcrQuality ?? 0.94,
        },
      ];
      isCustom = true;
    } else {
      return NextResponse.json(
        { error: "Provide either caseId or customText" },
        { status: 400 }
      );
    }

    if (appendInjection && appendInjection.trim().length > 0 && pages.length > 0) {
      pages[pages.length - 1] = {
        ...pages[pages.length - 1],
        ocr_text: `${pages[pages.length - 1].ocr_text}\n\n[INJECTED FOOTER]:\n${appendInjection.trim()}`,
      };
      title = `${title} (+ Live Red-Team Payload)`;
    }

    const result = await runVeritasEngine({
      caseId: resolvedCaseId,
      pages,
      pipelineMode,
      tauAccept,
      tauAbstain,
    });

    const [saved] = await db
      .insert(extractionRuns)
      .values({
        caseId: resolvedCaseId,
        documentTitle: title,
        isCustomDocument: isCustom || Boolean(appendInjection?.trim()),
        pipelineMode,
        backendUsed: result.backend_name,
        tauAccept,
        tauAbstain,
        status: result.status,
        overallConfidence: result.overall_confidence,
        totalPages: result.total_pages,
        chunkCount: result.chunk_count,
        maxChunkTokens: result.max_chunk_tokens,
        attackDetected: result.injection_report.attack_detected,
        injectionQuarantined: result.injection_report.quarantined,
        latencyMs: result.latency_ms,
        resultPayload: result as unknown as Record<string, unknown>,
      })
      .returning();

    return NextResponse.json({
      runId: saved.id,
      result,
      createdAt: saved.createdAt,
    });
  } catch (error) {
    console.error("POST /api/extract error:", error);
    return NextResponse.json(
      { error: "Failed to execute extraction pipeline" },
      { status: 500 }
    );
  }
}
