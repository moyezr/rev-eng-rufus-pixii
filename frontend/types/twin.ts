export type ScoreComponents = {
  intent_form: number;
  text_match: number;
  rating: number;
  review_count: number;
  price_value: number;
  bought_past_month?: number;
  rufus_observed?: number;
  rufus_brand_prior: number;
};

export type RankedProduct = {
  asin: string;
  title: string;
  url?: string | null;
  raw_price?: string | null;
  price_amount?: number | null;
  price_currency?: string | null;
  rating?: number | null;
  review_count?: number | null;
  bought_past_month?: number | null;
  image_url?: string | null;
  source?: string;
  rufus_mention_count?: number;
  rufus_reason?: string | null;
  detected_intent: string;
  score: number;
  score_components: ScoreComponents;
};

export type AskResponse = {
  query: string;
  answer: string;
  ranked_products: RankedProduct[];
};

export type EvidenceResponse = AskResponse & {
  rufus: {
    similarity: number;
    query_id?: string;
    question?: string;
    rufus_answer?: string;
    eval?: {
      scores?: Record<string, number>;
      rufus?: Record<string, unknown>;
      twin?: Record<string, unknown>;
    };
  };
};

export type SummaryResponse = {
  evals: {
    overall: number;
    product_token_overlap: number;
    form_overlap: number;
    brand_overlap: number;
    safety_match: number;
    signal_match: number;
    structure_match: number;
  };
  rufus: {
    total_queries: number;
    avg_answer_length: number;
    avg_estimated_product_count: number;
    top_forms: [string, number][];
    top_brands: [string, number][];
  };
};
