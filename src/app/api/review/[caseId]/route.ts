import { eq } from "drizzle-orm";
import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { db } from "@/db";
import { benchmarkCases } from "@/db/schema";
import { ensureDatabaseSeeded } from "@/db/seed";

export const dynamic = "force-dynamic";

const ReviewSchema = z.object({
  decision: z.enum([
    "APPROVED_VERIFIED",
    "ESCALATED_FRAUD",
    "REQUESTED_RESCAN",
  ]),
  note: z.string().min(3).max(500),
});

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ caseId: string }> }
) {
  try {
    await ensureDatabaseSeeded();
    const { caseId } = await context.params;
    const body = await request.json();
    const parsed = ReviewSchema.safeParse(body);
    if (!parsed.success) {
      return NextResponse.json(
        { error: "Invalid review payload", details: parsed.error.flatten() },
        { status: 400 }
      );
    }

    const [updated] = await db
      .update(benchmarkCases)
      .set({
        humanReviewDecision: parsed.data.decision,
        humanReviewerNote: parsed.data.note.trim(),
        reviewedAt: new Date(),
      })
      .where(eq(benchmarkCases.caseId, caseId))
      .returning();

    if (!updated) {
      return NextResponse.json(
        { error: `Case '${caseId}' not found` },
        { status: 404 }
      );
    }

    return NextResponse.json({ case: updated });
  } catch (error) {
    console.error("POST /api/review/[caseId] error:", error);
    return NextResponse.json(
      { error: "Failed to save human review resolution" },
      { status: 500 }
    );
  }
}
