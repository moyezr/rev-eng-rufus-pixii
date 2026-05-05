import { NextResponse } from "next/server";

import evals from "@/data/evals.json";
import analysis from "@/data/rufus_analysis.json";

export async function GET() {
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
