"use client";

import { FormEvent, useState } from "react";
import { ArrowLeft, ExternalLink, Loader2, Search, Sparkles, Star, Wand2 } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { RankedProduct } from "@/types/twin";

type AuditResponse = {
  targetQuery: string;
  intent: string;
  score: number;
  coverage: {
    covered: string[];
    missing: string[];
    score: number;
  };
  marketplace: {
    covered: string[];
    missing: string[];
    score: number;
  };
  suggestions: Array<{ type: string; priority: SuggestionPriority; text: string }>;
  titleRewrite: string;
  competitorPatterns: {
    topForms: [string, number][];
    topBrands: [string, number][];
    rankedProducts: RankedProduct[];
    closestRufusQuestion?: string;
    closestRufusAnswer?: string;
  };
};

type SuggestionPriority = "High" | "Medium" | "Low";

const priorityStyles: Record<SuggestionPriority, { card: string; badge: string; label: string }> = {
  High: {
    card: "border-[#ff6200]/35 bg-[#fff7f1]",
    badge: "border-[#ff6200]/30 bg-[#ff6200] text-white",
    label: "High impact",
  },
  Medium: {
    card: "border-[#0098f8]/30 bg-[#f0f8ff]",
    badge: "border-[#0098f8]/30 bg-[#0098f8] text-white",
    label: "Medium",
  },
  Low: {
    card: "border-slate-200 bg-white",
    badge: "border-slate-200 bg-slate-100 text-slate-700",
    label: "Low",
  },
};

const starter = {
  targetQuery: "best magnesium for seniors",
  title: "PureMag Magnesium Supplement 120 Tablets",
  bullets:
    "Supports daily wellness\nEasy to swallow tablets\nMade for adults\nNo artificial colours",
  description:
    "PureMag is a daily magnesium supplement for adults. Each bottle includes 120 vegetarian tablets for convenient daily use.",
};

function pct(value: number) {
  return `${Math.round(value * 100)}%`;
}

function imageFor(product: RankedProduct) {
  return product.image_url || "/rufus_logo.svg";
}

function compact(value?: number | null) {
  if (!value) return "n/a";
  return value >= 1000 ? `${Math.round(value / 1000)}K` : value.toLocaleString();
}

async function readJsonResponse(response: Response) {
  const text = await response.text();
  let payload: any = {};

  try {
    payload = text ? JSON.parse(text) : {};
  } catch {
    throw new Error(
      `Server returned ${response.headers.get("content-type") || "non-JSON"} instead of JSON. Restart the dev server if this happened after code changes.`
    );
  }

  if (!response.ok) {
    throw new Error(payload.error || `Request failed with status ${response.status}`);
  }

  return payload;
}

function ProductMini({ product }: { product: RankedProduct }) {
  return (
    <div className="grid grid-cols-[64px_1fr] gap-3 rounded-lg border bg-white p-3">
      <div className="aspect-square overflow-hidden rounded-md border bg-white">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={imageFor(product)} alt="" className="h-full w-full object-contain p-1" />
      </div>
      <div className="min-w-0">
        <div className="flex gap-2">
          <div className="line-clamp-2 flex-1 text-sm font-semibold">{product.title}</div>
          {product.url ? (
            <a href={product.url} target="_blank" rel="noreferrer" className="text-muted-foreground hover:text-primary">
              <ExternalLink className="size-3.5" />
            </a>
          ) : null}
        </div>
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <Star className="size-3 text-[#ff6200]" />
            {product.rating ?? "n/a"}
          </span>
          <span>{compact(product.review_count)} reviews</span>
          <span>{compact(product.bought_past_month)} bought</span>
          <span>{product.raw_price?.replace("\u00a0", " ") ?? "price n/a"}</span>
        </div>
      </div>
    </div>
  );
}

export default function AuditPage() {
  const [form, setForm] = useState(starter);
  const [result, setResult] = useState<AuditResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/audit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      const payload = await readJsonResponse(response);
      setResult(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audit failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#f7faf9]">
      <header className="border-b bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <Image src="/rufus_logo.svg" alt="Rufus" width={40} height={34} className="h-9 w-auto" />
            <div>
              <h1 className="text-lg font-semibold tracking-tight">Rufus SEO Audit</h1>
              <p className="text-xs text-muted-foreground">Listing recommendations from reverse-engineered Rufus signals</p>
            </div>
          </div>
          <Button asChild variant="outline" size="sm">
            <Link href="/">
              <ArrowLeft />
              Chat demo
            </Link>
          </Button>
        </div>
      </header>

      <div className="mx-auto grid max-w-7xl gap-4 px-4 py-4 sm:px-6 lg:grid-cols-[440px_1fr] lg:px-8">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Search className="size-4 text-primary" />
              Product listing
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={submit} className="space-y-4">
              <label className="block">
                <span className="text-sm font-medium">Target Rufus query</span>
                <Input
                  value={form.targetQuery}
                  onChange={(event) => setForm({ ...form, targetQuery: event.target.value })}
                  className="mt-1"
                />
              </label>
              <label className="block">
                <span className="text-sm font-medium">Listing title</span>
                <textarea
                  value={form.title}
                  onChange={(event) => setForm({ ...form, title: event.target.value })}
                  rows={3}
                  className="mt-1 w-full rounded-md border bg-white px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
              </label>
              <label className="block">
                <span className="text-sm font-medium">Bullets</span>
                <textarea
                  value={form.bullets}
                  onChange={(event) => setForm({ ...form, bullets: event.target.value })}
                  rows={6}
                  className="mt-1 w-full rounded-md border bg-white px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
              </label>
              <label className="block">
                <span className="text-sm font-medium">Description</span>
                <textarea
                  value={form.description}
                  onChange={(event) => setForm({ ...form, description: event.target.value })}
                  rows={5}
                  className="mt-1 w-full rounded-md border bg-white px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
              </label>
              <Button className="w-full" disabled={loading}>
                {loading ? <Loader2 className="animate-spin" /> : <Wand2 />}
                Audit listing
              </Button>
              {error ? <div className="rounded-md border border-destructive/30 bg-destructive/10 p-3 text-sm">{error}</div> : null}
            </form>
          </CardContent>
        </Card>

        <section className="grid gap-4">
          {!result ? (
            <Card>
              <CardContent className="flex min-h-[560px] flex-col items-center justify-center p-8 text-center">
                <div className="mb-4 flex size-12 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                  <Sparkles className="size-5" />
                </div>
                <h2 className="text-xl font-semibold">Turn Rufus patterns into listing actions</h2>
                <p className="mt-2 max-w-xl text-sm leading-6 text-muted-foreground">
                  Paste a product listing and target shopper query. The audit compares your metadata against phrases,
                  forms, and marketplace signals that repeatedly appeared in Rufus answers.
                </p>
              </CardContent>
            </Card>
          ) : (
            <>
              <Card>
                <CardContent className="grid gap-4 p-5 sm:grid-cols-[150px_1fr]">
                  <div className="rounded-lg border bg-white p-4 text-center">
                    <div className="text-4xl font-semibold text-primary">{result.score}</div>
                    <div className="mt-1 text-xs text-muted-foreground">Rufus SEO score</div>
                    <Badge className="mt-3">{result.intent}</Badge>
                  </div>
                  <div>
                    <h2 className="text-lg font-semibold">Recommended title direction</h2>
                    <p className="mt-2 rounded-md border bg-muted/40 p-3 text-sm leading-6">{result.titleRewrite}</p>
                    <div className="mt-4 grid gap-3 sm:grid-cols-2">
                      <div>
                        <div className="mb-1 flex justify-between text-xs text-muted-foreground">
                          <span>Phrase coverage</span>
                          <span>{pct(result.coverage.score)}</span>
                        </div>
                        <div className="h-2 rounded-sm bg-muted">
                          <div className="h-full rounded-sm bg-primary" style={{ width: pct(result.coverage.score) }} />
                        </div>
                      </div>
                      <div>
                        <div className="mb-1 flex justify-between text-xs text-muted-foreground">
                          <span>Marketplace signals</span>
                          <span>{pct(result.marketplace.score)}</span>
                        </div>
                        <div className="h-2 rounded-sm bg-muted">
                          <div className="h-full rounded-sm bg-primary" style={{ width: pct(result.marketplace.score) }} />
                        </div>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle>Suggested listing changes</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {result.suggestions.slice(0, 10).map((item, index) => {
                      const priority = item.priority || "Low";
                      const styles = priorityStyles[priority];
                      return (
                      <div key={`${item.text}-${index}`} className={`rounded-md border p-3 text-sm leading-6 ${styles.card}`}>
                        <div className="mb-2 flex flex-wrap gap-2">
                          <Badge variant="outline">{item.type}</Badge>
                          <Badge variant="outline" className={styles.badge}>
                            {styles.label}
                          </Badge>
                        </div>
                        <div>{item.text}</div>
                      </div>
                    )})}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Phrase gaps</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <div>
                      <div className="mb-2 text-xs font-semibold uppercase text-muted-foreground">Missing high-signal phrases</div>
                      <div className="flex flex-wrap gap-2">
                        {result.coverage.missing.slice(0, 14).map((phrase) => (
                          <Badge key={phrase} variant="outline">
                            {phrase}
                          </Badge>
                        ))}
                      </div>
                    </div>
                    <div>
                      <div className="mb-2 text-xs font-semibold uppercase text-muted-foreground">Already covered</div>
                      <div className="flex flex-wrap gap-2">
                        {result.coverage.covered.length ? (
                          result.coverage.covered.map((phrase) => (
                            <Badge key={phrase} variant="secondary">
                              {phrase}
                            </Badge>
                          ))
                        ) : (
                          <span className="text-sm text-muted-foreground">No high-signal Rufus phrases detected yet.</span>
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </div>

              <Card>
                <CardHeader>
                  <CardTitle>What Rufus winners look like</CardTitle>
                </CardHeader>
                <CardContent className="grid gap-3 lg:grid-cols-2">
                  {result.competitorPatterns.rankedProducts.map((product) => (
                    <ProductMini key={product.asin} product={product} />
                  ))}
                </CardContent>
              </Card>
            </>
          )}
        </section>
      </div>
    </main>
  );
}
