import evalsData from "@/data/evals.json";
import productsData from "@/data/products.json";
import rufusAnalysisData from "@/data/rufus_analysis.json";
import rufusAnswersData from "@/data/rufus_answers.json";
import rufusProductsData from "@/data/rufus_products.json";
import { buildTwinAnswer, loadProductCatalog, rankProducts } from "@/lib/server/twin-engine";
import type { RankedProduct } from "@/types/twin";

export type TwinContext = {
  query: string;
  answer: string;
  ranked_products: RankedProduct[];
};

export async function runTwin(query: string, limit = 5): Promise<TwinContext> {
  const catalog = loadProductCatalog(productsData, rufusProductsData);
  const ranked = rankProducts(query, catalog, rufusAnalysisData);
  return {
    query,
    answer: buildTwinAnswer(query, ranked, limit),
    ranked_products: ranked.slice(0, limit),
  };
}

function normalize(text: string) {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function tokenSet(text: string) {
  return new Set(normalize(text).split(" ").filter((token) => token.length > 2));
}

function jaccard(left: Set<string>, right: Set<string>) {
  if (!left.size && !right.size) return 1;
  let shared = 0;
  for (const item of left) {
    if (right.has(item)) shared += 1;
  }
  return shared / (left.size + right.size - shared);
}

export async function findClosestRufus(query: string) {
  const answers = rufusAnswersData as Array<{ query_id: string; question: string; rufus_answer: string }>;
  const evals = (evalsData as { evals: Array<Record<string, unknown>> }).evals;
  const queryTokens = tokenSet(query);
  const match = answers
    .map((answer) => ({
      answer,
      score: jaccard(queryTokens, tokenSet(answer.question || "")),
    }))
    .sort((a, b) => b.score - a.score)[0];

  const evalRecord = evals.find((item) => item.query_id === match?.answer.query_id);
  return {
    similarity: match?.score ?? 0,
    query_id: match?.answer.query_id,
    question: match?.answer.question,
    rufus_answer: match?.answer.rufus_answer,
    eval: evalRecord,
  };
}

export async function getEvidence(query: string, limit = 5) {
  const [twin, rufus] = await Promise.all([runTwin(query, limit), findClosestRufus(query)]);
  return { ...twin, rufus };
}
