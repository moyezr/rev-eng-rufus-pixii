import fs from "node:fs/promises";
import path from "node:path";

import { PROJECT_ROOT, getEvidence } from "@/lib/server/twin";

type ListingInput = {
  targetQuery: string;
  title: string;
  bullets: string;
  description: string;
};

type SuggestionPriority = "High" | "Medium" | "Low";

const intentKeywords: Record<string, string[]> = {
  audience: ["senior", "elderly", "older", "over 50", "over 60", "women", "men"],
  sleep: ["sleep", "night", "relaxation", "bed"],
  digestion: ["constipation", "bowel", "stomach", "diarrhea", "regular"],
  muscles: ["muscle", "cramp", "leg", "athlete", "workout"],
  anxiety_stress: ["anxiety", "stress", "mood", "calm", "calming"],
  budget: ["budget", "cheap", "under", "value", "price"],
  form_factor: ["gummy", "gummies", "capsule", "liquid", "powder", "tablet"],
  comparison: [" vs ", "compare", "difference"],
  constraints: ["vegan", "non gmo", "gluten", "artificial", "third party"],
  safety: ["safe", "kidney", "medication", "blood pressure", "too much", "doctor", "daily"],
};

const phraseBank: Record<string, string[]> = {
  audience: [
    "magnesium glycinate",
    "chelated magnesium",
    "high absorption",
    "gentle on stomach",
    "supports bone health",
    "supports heart health",
    "muscle recovery",
    "sleep quality",
    "elemental magnesium",
  ],
  sleep: [
    "magnesium glycinate",
    "bisglycinate",
    "sleep support",
    "relaxation",
    "calm",
    "gentle on stomach",
    "high absorption",
    "non-laxative",
  ],
  digestion: [
    "magnesium citrate",
    "digestive support",
    "regular bowel movements",
    "constipation support",
    "gentle formula",
    "elemental magnesium",
  ],
  muscles: [
    "muscle recovery",
    "muscle cramps",
    "magnesium glycinate",
    "magnesium malate",
    "nerve health",
    "post-workout",
    "high absorption",
  ],
  anxiety_stress: [
    "stress relief",
    "calm",
    "relaxation",
    "magnesium glycinate",
    "sleep quality",
    "nerve health",
    "gentle on stomach",
  ],
  budget: [
    "value pack",
    "cost per serving",
    "high absorption",
    "120 tablets",
    "elemental magnesium",
    "trusted formula",
  ],
  constraints: [
    "vegan",
    "gluten free",
    "non GMO",
    "no artificial sweeteners",
    "third party tested",
    "clean label",
  ],
  safety: [
    "consult a healthcare professional",
    "recommended dosage",
    "elemental magnesium",
    "kidney disease warning",
    "medication interactions",
    "start with a lower dose",
  ],
  form_factor: [
    "capsules",
    "tablets",
    "gummies",
    "easy to swallow",
    "sugar free",
    "servings per bottle",
  ],
  comparison: [
    "magnesium glycinate",
    "magnesium citrate",
    "magnesium oxide",
    "absorption",
    "digestive tolerance",
    "elemental magnesium",
  ],
};

function normalize(text: string) {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, " ").replace(/\s+/g, " ").trim();
}

function includesPhrase(text: string, phrase: string) {
  return normalize(text).includes(normalize(phrase));
}

function detectIntent(query: string) {
  const lower = query.toLowerCase();
  if (intentKeywords.safety.some((keyword) => lower.includes(keyword))) return "safety";
  if (intentKeywords.comparison.some((keyword) => lower.includes(keyword))) return "comparison";
  const scored = Object.entries(intentKeywords)
    .map(([intent, words]) => [intent, words.filter((word) => lower.includes(word)).length] as const)
    .sort((a, b) => b[1] - a[1]);
  return scored[0]?.[1] ? scored[0][0] : "audience";
}

function weightedCoverage(listing: string, title: string, phrases: string[]) {
  const covered = phrases.filter((phrase) => includesPhrase(listing, phrase));
  const titleCovered = phrases.filter((phrase) => includesPhrase(title, phrase));
  return {
    covered,
    missing: phrases.filter((phrase) => !covered.includes(phrase)),
    score: phrases.length ? Math.min((covered.length + titleCovered.length * 0.6) / phrases.length, 1) : 0,
  };
}

function marketplaceScore(input: ListingInput) {
  const text = `${input.title}\n${input.bullets}\n${input.description}`;
  const signals = [
    ["Rating mentioned", /\b[1-5]\.[0-9]\b|stars?/i.test(text)],
    ["Review count mentioned", /\breviews?\b|\([0-9][0-9,]+\)/i.test(text)],
    ["Bought/month signal", /bought in past month|monthly sales|sold/i.test(text)],
    ["Price or value signal", /₹|rs\.?|price|value|cost per serving/i.test(text)],
    ["Serving count", /\b[0-9]+\s*(tablets|capsules|gummies|servings)\b/i.test(text)],
  ] as const;
  const covered = signals.filter(([, ok]) => ok).map(([label]) => label);
  return {
    covered,
    missing: signals.filter(([, ok]) => !ok).map(([label]) => label),
    score: covered.length / signals.length,
  };
}

function topCompetitorPhrases(products: Array<Record<string, unknown>>) {
  const text = products
    .slice(0, 5)
    .map((product) => `${product.title || ""} ${product.rufus_reason || ""}`)
    .join(" ");
  const candidates = [
    "high absorption",
    "chelated",
    "glycinate",
    "bisglycinate",
    "gentle on stomach",
    "sleep",
    "muscle recovery",
    "nerve health",
    "stress relief",
    "elemental magnesium",
    "zinc",
    "vitamin b6",
    "vitamin d3",
  ];
  return candidates.filter((phrase) => includesPhrase(text, phrase));
}

export async function auditListing(input: ListingInput) {
  const [analysisRaw, evidence] = await Promise.all([
    fs.readFile(path.join(PROJECT_ROOT, "data", "rufus_analysis.json"), "utf-8"),
    getEvidence(input.targetQuery, 5),
  ]);
  const analysis = JSON.parse(analysisRaw);
  const intent = detectIntent(input.targetQuery);
  const listingText = `${input.title}\n${input.bullets}\n${input.description}`;
  const intentPhrases = Array.from(new Set([...(phraseBank[intent] || phraseBank.audience), ...topCompetitorPhrases(evidence.ranked_products)]));
  const coverage = weightedCoverage(listingText, input.title, intentPhrases);
  const market = marketplaceScore(input);
  const titleLengthScore = input.title.length >= 80 && input.title.length <= 180 ? 1 : input.title.length > 40 ? 0.6 : 0.25;
  const overall = Math.round((coverage.score * 0.55 + market.score * 0.25 + titleLengthScore * 0.2) * 100);

  const highImpactPhrases = new Set([
    "magnesium glycinate",
    "high absorption",
    "chelated magnesium",
    "chelated",
    "gentle on stomach",
    "magnesium citrate",
    "sleep support",
    "elemental magnesium",
  ]);

  const suggestions = [
    ...coverage.missing.slice(0, 8).map((phrase) => ({
      type: "Phrase",
      priority: (highImpactPhrases.has(phrase) ? "High" : "Medium") as SuggestionPriority,
      text: `Add "${phrase}" where accurate, ideally in the title or first two bullets.`,
    })),
    ...market.missing.slice(0, 4).map((signal) => ({
      type: "Signal",
      priority: (signal === "Bought/month signal" || signal === "Review count mentioned" ? "Medium" : "Low") as SuggestionPriority,
      text: `Surface ${signal.toLowerCase()} if available on the listing.`,
    })),
  ];

  const titleRewrite = [
    input.title.split("|")[0].trim(),
    coverage.missing.includes("magnesium glycinate") ? "Magnesium Glycinate" : null,
    coverage.missing.includes("high absorption") ? "High Absorption" : null,
    coverage.missing.includes("chelated magnesium") || coverage.missing.includes("chelated") ? "Chelated Formula" : null,
    intent === "sleep" ? "Sleep & Relaxation Support" : null,
    intent === "audience" ? "Gentle on Stomach for Adults & Seniors" : null,
    intent === "muscles" ? "Muscle Recovery & Nerve Health" : null,
  ]
    .filter(Boolean)
    .join(" | ");

  return {
    targetQuery: input.targetQuery,
    intent,
    score: overall,
    coverage,
    marketplace: market,
    titleLengthScore,
    suggestions,
    titleRewrite,
    competitorPatterns: {
      topForms: analysis.summary.intent_summary?.[intent]?.top_forms || analysis.summary.top_forms.slice(0, 5),
      topBrands: analysis.summary.intent_summary?.[intent]?.top_brands || analysis.summary.top_brands.slice(0, 5),
      rankedProducts: evidence.ranked_products.slice(0, 4),
      closestRufusQuestion: evidence.rufus.question,
      closestRufusAnswer: evidence.rufus.rufus_answer,
    },
  };
}
