import { asc } from "drizzle-orm";
import { NextRequest, NextResponse } from "next/server";
import { db } from "@/db";
import { benchmarkCases } from "@/db/schema";
import { ensureDatabaseSeeded } from "@/db/seed";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  try {
    await ensureDatabaseSeeded();
    const { searchParams } = new URL(request.url);
    const category = searchParams.get("category");
    const status = searchParams.get("status");
    const search = searchParams.get("search")?.trim().toLowerCase();

    let rows = await db
      .select()
      .from(benchmarkCases)
      .orderBy(asc(benchmarkCases.caseId));

    if (category && category !== "all") {
      rows = rows.filter((r) => r.category === category);
    }
    if (status && status !== "all") {
      rows = rows.filter((r) => r.veritasStatus === status);
    }
    if (search) {
      rows = rows.filter(
        (r) =>
          r.caseId.toLowerCase().includes(search) ||
          r.title.toLowerCase().includes(search) ||
          r.notes.toLowerCase().includes(search)
      );
    }

    return NextResponse.json({ cases: rows, count: rows.length });
  } catch (error) {
    console.error("GET /api/cases error:", error);
    return NextResponse.json(
      { error: "Failed to fetch benchmark cases" },
      { status: 500 }
    );
  }
}
