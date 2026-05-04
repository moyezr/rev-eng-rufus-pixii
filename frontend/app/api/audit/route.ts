import { NextResponse } from "next/server";

import { auditListing } from "@/lib/server/audit";

export async function POST(request: Request) {
  const body = await request.json();
  const targetQuery = String(body.targetQuery || "").trim();
  const title = String(body.title || "").trim();
  const bullets = String(body.bullets || "").trim();
  const description = String(body.description || "").trim();

  if (!targetQuery || !title) {
    return NextResponse.json({ error: "Target query and title are required" }, { status: 400 });
  }

  try {
    return NextResponse.json(await auditListing({ targetQuery, title, bullets, description }));
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Failed to audit listing" },
      { status: 500 },
    );
  }
}
