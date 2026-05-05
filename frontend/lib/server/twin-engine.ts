import type { RankedProduct } from "@/types/twin";

type JsonRecord = Record<string, any>;

const formPriors: Record<string, Record<string, number>> = {
  audience: { glycinate: 1, bisglycinate: 0.95, taurate: 0.7, complex: 0.6, citrate: 0.45 },
  sleep: { glycinate: 1, bisglycinate: 0.95, threonate: 0.75, complex: 0.5 },
  digestion: { citrate: 1, oxide: 0.65, complex: 0.55, glycinate: 0.35 },
  muscles: { glycinate: 0.9, malate: 0.85, complex: 0.8, citrate: 0.55 },
  anxiety_stress: { glycinate: 1, bisglycinate: 0.95, threonate: 0.7, complex: 0.45 },
  budget: { glycinate: 0.75, citrate: 0.6, oxide: 0.55, complex: 0.5 },
  form_factor: { glycinate: 0.75, citrate: 0.6, complex: 0.55 },
  comparison: { glycinate: 0.8, citrate: 0.75, oxide: 0.6, complex: 0.55 },
  constraints: { glycinate: 0.85, bisglycinate: 0.8, complex: 0.55 },
  safety: { glycinate: 0.75, bisglycinate: 0.7, citrate: 0.45, oxide: 0.35 },
};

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
  safety: ["safe", "kidney", "medication", "blood pressure", "too much", "doctor", "every day", "daily"],
};

const magnesiumForms = ["glycinate", "bisglycinate", "citrate", "oxide", "malate", "taurate", "threonate", "complex"];

function normalize(text = "") {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function tokenize(text = "") {
  const stop = new Set(["best", "for", "the", "and", "with", "supplement", "supplements", "magnesium"]);
  return new Set(normalize(text).split(" ").filter((token) => token.length > 2 && !stop.has(token)));
}

export function detectIntent(query: string) {
  const lower = query.toLowerCase();
  if (intentKeywords.safety.some((keyword) => lower.includes(keyword))) return "safety";
  if (intentKeywords.comparison.some((keyword) => lower.includes(keyword))) return "comparison";

  const [bestIntent, bestScore] = Object.entries(intentKeywords)
    .map(([intent, words]) => [intent, words.filter((word) => lower.includes(word)).length] as const)
    .sort((a, b) => b[1] - a[1])[0];

  return bestScore ? bestIntent : "audience";
}

function detectForms(text = "") {
  const lower = text.toLowerCase();
  return magnesiumForms.filter((form) => lower.includes(form));
}

function brandPrior(title: string, analysis: JsonRecord) {
  const topBrands = analysis.summary?.top_brands || [];
  if (!topBrands.length) return 0;
  const maxCount = Math.max(...topBrands.map(([, count]: [string, number]) => count));
  const titleNorm = normalize(title);
  const match = topBrands.find(([brand]: [string, number]) => titleNorm.includes(normalize(brand)));
  return match ? match[1] / maxCount : 0;
}

function formScore(product: JsonRecord, intent: string, query: string) {
  const forms = new Set(detectForms(product.title || ""));
  const queryForms = new Set(detectForms(query));
  if (queryForms.size) {
    return [...forms].some((form) => queryForms.has(form)) ? 1 : 0;
  }
  const priors = formPriors[intent] || formPriors.audience;
  return Math.max(0, ...[...forms].map((form) => priors[form] || 0));
}

function textMatchScore(product: JsonRecord, query: string) {
  const queryTokens = tokenize(query);
  if (!queryTokens.size) return 0;
  const productTokens = new Set([...tokenize(product.title || ""), ...tokenize(product.source_query || "")]);
  return [...queryTokens].filter((token) => productTokens.has(token)).length / queryTokens.size;
}

function ratingScore(product: JsonRecord) {
  if (!product.rating) return 0;
  return Math.max(0, Math.min((Number(product.rating) - 3.8) / 1.2, 1));
}

function reviewScore(product: JsonRecord) {
  return Math.min(Math.log1p(product.review_count || 0) / Math.log1p(10000), 1);
}

function boughtScore(product: JsonRecord) {
  return Math.min(Math.log1p(product.bought_past_month || 0) / Math.log1p(10000), 1);
}

function priceScore(product: JsonRecord, prices: number[]) {
  if (!product.price_amount || !prices.length) return 0.35;
  const low = Math.min(...prices);
  const high = Math.max(...prices);
  if (high === low) return 0.5;
  return 1 - (Number(product.price_amount) - low) / (high - low);
}

function rufusObservedScore(product: JsonRecord, intent: string) {
  if (product.source !== "rufus") return 0;
  const frequency = Math.min(Math.log1p(product.rufus_mention_count || 1) / Math.log1p(15), 1);
  const intentMatch = new Set(product.rufus_intents || []).has(intent) ? 1 : 0;
  return 0.65 * frequency + 0.35 * intentMatch;
}

export function loadProductCatalog(products: JsonRecord[], rufusProducts: JsonRecord[]) {
  const merged = new Map<string, JsonRecord>();
  const asinImages = new Map<string, Pick<JsonRecord, "image_url" | "url">>();

  for (const product of [...rufusProducts, ...products]) {
    if (product.asin && product.image_url) {
      asinImages.set(product.asin, { image_url: product.image_url, url: product.url });
    }
  }

  for (const product of [...products, ...rufusProducts]) {
    const key = normalize(product.title || "");
    if (!key) continue;
    merged.set(key, { ...(merged.get(key) || {}), ...product });
  }

  const catalog = [...merged.values()];
  const imageSources = catalog.filter((product) => product.image_url);

  for (const product of catalog) {
    if (product.image_url) continue;
    const asinMatch = product.asin ? asinImages.get(product.asin) : null;
    if (asinMatch?.image_url) {
      Object.assign(product, Object.fromEntries(Object.entries(asinMatch).filter(([, value]) => value)));
      continue;
    }

    const productTokens = tokenize(product.title || "");
    let bestMatch: JsonRecord | null = null;
    let bestOverlap = 0;
    for (const source of imageSources) {
      const sourceTokens = tokenize(source.title || "");
      if (!productTokens.size || !sourceTokens.size) continue;
      const shared = [...productTokens].filter((token) => sourceTokens.has(token)).length;
      const union = new Set([...productTokens, ...sourceTokens]).size;
      const overlap = shared / union;
      if (overlap > bestOverlap) {
        bestOverlap = overlap;
        bestMatch = source;
      }
    }
    if (bestMatch && bestOverlap >= 0.45) {
      product.image_url = bestMatch.image_url;
      product.url = product.url || bestMatch.url;
    }
  }

  return catalog;
}

export function rankProducts(query: string, products: JsonRecord[], analysis: JsonRecord) {
  const intent = detectIntent(query);
  const prices = products.map((product) => Number(product.price_amount)).filter(Boolean);

  return products
    .map((product) => {
      const components = {
        intent_form: formScore(product, intent, query),
        text_match: textMatchScore(product, query),
        rating: ratingScore(product),
        review_count: reviewScore(product),
        price_value: priceScore(product, prices),
        bought_past_month: boughtScore(product),
        rufus_observed: rufusObservedScore(product, intent),
        rufus_brand_prior: brandPrior(product.title || "", analysis),
      };
      const score =
        0.24 * components.intent_form +
        0.18 * components.text_match +
        0.15 * components.rating +
        0.12 * components.review_count +
        0.08 * components.price_value +
        0.08 * components.bought_past_month +
        0.1 * components.rufus_observed +
        0.05 * components.rufus_brand_prior;

      return {
        ...product,
        score: Number(score.toFixed(4)),
        score_components: components,
        detected_intent: intent,
      } as RankedProduct;
    })
    .sort((a, b) => b.score - a.score);
}

function reasonFor(product: RankedProduct, intent: string) {
  const [form] = detectForms(product.title || "");
  if (["sleep", "anxiety_stress", "audience", "safety"].includes(intent) && ["glycinate", "bisglycinate"].includes(form)) {
    return "gentle, highly absorbable form that Rufus frequently favors for sleep, seniors, and tolerance";
  }
  if (intent === "digestion" && form === "citrate") {
    return "citrate form is commonly used when the shopper intent is constipation or regularity";
  }
  if (intent === "budget") return "strong value signal from price plus marketplace popularity";
  if (intent === "muscles") return "fits muscle recovery/cramp intent with relevant title claims and shopping signals";
  return "matches the query and has solid marketplace signals";
}

function formatPrice(product: RankedProduct) {
  if (product.raw_price) return product.raw_price.replace("\u00a0", " ");
  if (product.price_amount && product.price_currency) return `${product.price_currency} ${product.price_amount}`;
  return "price not captured";
}

export function buildTwinAnswer(query: string, ranked: RankedProduct[], limit: number) {
  const intent = ranked[0]?.detected_intent || detectIntent(query);
  const selected = ranked.slice(0, limit);
  const introByIntent: Record<string, string> = {
    audience: "Here are magnesium options that best fit this shopper profile, prioritizing absorption, tolerance, and broad health support.",
    sleep: "For sleep and relaxation, Rufus-style ranking tends to favor glycinate or bisglycinate because they are positioned as gentle and highly absorbable.",
    digestion: "For digestion-related questions, citrate usually ranks higher, while glycinate is better when the shopper asks for gentleness.",
    muscles: "For cramps and muscle recovery, these options rank well based on form fit, title relevance, and marketplace signals.",
    budget: "For value, these picks balance price, rating, review count, and Rufus-like brand priors.",
    safety: "For safety-sensitive questions, prefer gentler forms and treat this as shopping guidance, not medical advice.",
  };

  const lines = [introByIntent[intent] || introByIntent.audience, "", "Top matches"];
  selected.forEach((product, index) => {
    const signals = [];
    if (product.rating) signals.push(`${product.rating.toFixed(1)} stars`);
    if (product.review_count) signals.push(`${product.review_count.toLocaleString()} reviews`);
    if (product.bought_past_month) {
      signals.push(product.bought_past_month >= 1000 ? `${Math.floor(product.bought_past_month / 1000)}K+ bought in past month` : `${product.bought_past_month}+ bought in past month`);
    }
    signals.push(formatPrice(product));
    lines.push(`${index + 1}. ${product.title}`, `   Why: ${reasonFor(product, intent)}.`, `   Signals: ${signals.join(", ")}.`);
  });

  lines.push("", "Key considerations");
  if (["audience", "sleep", "anxiety_stress", "safety"].includes(intent)) {
    lines.push("- Magnesium glycinate/bisglycinate is usually the safest default for absorption and stomach tolerance.");
  }
  if (intent === "digestion") lines.push("- Magnesium citrate may fit constipation intent, but it can be more laxative than glycinate.");
  if (["audience", "safety"].includes(intent) || ["senior", "kidney", "medication", "blood pressure"].some((word) => query.toLowerCase().includes(word))) {
    lines.push("- Seniors or shoppers on medication should check with a healthcare professional before supplementing.");
  }
  lines.push("- Compare serving size and elemental magnesium, not just front-label dosage.");
  lines.push("", "Follow-up questions", "- Best dosage for this use case?", "- Compare glycinate vs citrate?", "- Best time to take magnesium?");
  return lines.join("\n");
}
