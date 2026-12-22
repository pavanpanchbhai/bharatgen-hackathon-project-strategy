import { desc } from "drizzle-orm";
import { NextResponse } from "next/server";
import { db } from "@/db";
import { benchmarkCases, evaluationRuns, extractionRuns } from "@/db/schema";
import { ensureDatabaseSeeded } from "@/db/seed";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    await ensureDatabaseSeeded();

    const [latestEval] = await db
      .select()
      .from(evaluationRuns)
      .orderBy(desc(evaluationRuns.createdAt))
      .limit(1);

    const evalHistory = await db
      .select({
        id: evaluationRuns.id,
        runLabel: evaluationRuns.runLabel,
        tauAccept: evaluationRuns.tauAccept,
        tauAbstain: evaluationRuns.tauAbstain,
        veritasMetrics: evaluationRuns.veritasMetrics,
        createdAt: evaluationRuns.createdAt,
      })
      .from(evaluationRuns)
      .orderBy(desc(evaluationRuns.createdAt))
      .limit(8);

    const recentRuns = await db
      .select()
      .from(extractionRuns)
      .orderBy(desc(extractionRuns.createdAt))
      .limit(12);

    const allCases = await db.select().from(benchmarkCases);
    const reviewQueueTotal = allCases.filter((c) => c.veritasStatus === "REVIEW").length;
    const reviewResolved = allCases.filter(
      (c) => c.veritasStatus === "REVIEW" && c.humanReviewDecision !== null
    ).length;

    return NextResponse.json({
      latestEval,
      evalHistory,
      recentRuns,
      reviewQueue: {
        total: reviewQueueTotal,
        resolved: reviewResolved,
        pending: reviewQueueTotal - reviewResolved,
      },
      vllmConfigured: Boolean(process.env.PATRAM_VLLM_URL),
    });
  } catch (error) {
    console.error("GET /api/overview error:", error);
    return NextResponse.json(
      { error: "Failed to load evaluation overview" },
      { status: 500 }
    );
  }
}
