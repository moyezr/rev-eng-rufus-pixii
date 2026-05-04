import { NextResponse } from "next/server";

import { getEvidence } from "@/lib/server/twin";

export async function POST(request: Request) {
  const body = await request.json();
  const query = String(body.query || "").trim();
  const limit = Math.min(Math.max(Number(body.limit || 5), 1), 8);

  if (!query) {
    return NextResponse.json({ error: "Query is required" }, { status: 400 });
  }

  try {
    return NextResponse.json(await getEvidence(query, limit));
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to build evidence" },
      { status: 500 },
    );
  }
}
