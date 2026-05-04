import fs from "node:fs/promises";
import path from "node:path";

import { NextResponse } from "next/server";

const PROJECT_ROOT = path.resolve(process.cwd(), "..");

export async function GET() {
  const [evalsRaw, analysisRaw] = await Promise.all([
    fs.readFile(path.join(PROJECT_ROOT, "data", "evals.json"), "utf-8"),
    fs.readFile(path.join(PROJECT_ROOT, "data", "rufus_analysis.json"), "utf-8"),
  ]);

  const evals = JSON.parse(evalsRaw);
  const analysis = JSON.parse(analysisRaw);

  return NextResponse.json({
    evals: evals.summary.average_scores,
    rufus: {
      total_queries: analysis.summary.total_queries,
      avg_answer_length: analysis.summary.avg_answer_length,
      avg_estimated_product_count: analysis.summary.avg_estimated_product_count,
      top_forms: analysis.summary.top_forms.slice(0, 6),
      top_brands: analysis.summary.top_brands.slice(0, 8),
    },
  });
}
