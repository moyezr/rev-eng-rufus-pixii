"use client";

import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { DefaultChatTransport } from "ai";
import { useChat } from "@ai-sdk/react";
import { ArrowUp, Bot, ExternalLink, Loader2, Search, ShieldCheck, Sparkles, Star } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { EvidenceResponse, RankedProduct } from "@/types/twin";

const examples = [
  "best magnesium for seniors",
  "magnesium oxide vs glycinate",
  "which magnesium should I avoid with kidney problems",
  "best magnesium for sleep",
];

function compact(value?: number | null) {
  if (!value) return "n/a";
  if (value >= 1000) return `${Math.round(value / 1000)}K`;
  return value.toLocaleString();
}

function scorePct(value?: number) {
  return `${Math.round((value ?? 0) * 100)}%`;
}

function productImage(product: RankedProduct) {
  return product.image_url || "/rufus_logo.svg";
}

function productRationale(product: RankedProduct) {
  const components = product.score_components;
  const items = [];
  if (components.intent_form >= 0.75) items.push("Strong form match");
  if (components.text_match >= 0.5) items.push("Query match");
  if ((components.rufus_observed ?? 0) >= 0.5) items.push("Rufus-backed");
  if (components.review_count >= 0.8) items.push("High review signal");
  if (components.price_value >= 0.75) items.push("Good value");
  return items.slice(0, 4);
}

function Markdown({ children }: { children: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        h1: ({ ...props }) => <h1 className="mb-3 text-xl font-semibold" {...props} />,
        h2: ({ ...props }) => <h2 className="mb-2 mt-5 text-base font-semibold" {...props} />,
        h3: ({ ...props }) => <h3 className="mb-2 mt-4 text-sm font-semibold" {...props} />,
        p: ({ ...props }) => <p className="mb-3 leading-7" {...props} />,
        ul: ({ ...props }) => <ul className="mb-4 ml-5 list-disc space-y-1.5" {...props} />,
        ol: ({ ...props }) => <ol className="mb-4 ml-5 list-decimal space-y-1.5" {...props} />,
        li: ({ ...props }) => <li className="leading-7" {...props} />,
        strong: ({ ...props }) => <strong className="font-semibold text-foreground" {...props} />,
      }}
    >
      {children}
    </ReactMarkdown>
  );
}

function MessageText({ parts }: { parts: Array<{ type: string; text?: string }> }) {
  const text = parts.map((part) => (part.type === "text" ? part.text || "" : "")).join("");
  return <Markdown>{text}</Markdown>;
}

function ProductCard({ product, index }: { product: RankedProduct; index: number }) {
  const rationale = productRationale(product);

  return (
    <div className="grid grid-cols-[72px_1fr] gap-3 rounded-lg border bg-card p-3">
      <div className="relative aspect-square overflow-hidden rounded-md border bg-white">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={productImage(product)} alt="" className="h-full w-full object-contain p-1.5" />
      </div>
      <div className="min-w-0">
        <div className="mb-2 flex flex-wrap items-center gap-1.5">
          <Badge variant="outline">#{index + 1}</Badge>
          <Badge>{product.score.toFixed(2)}</Badge>
          {product.source === "rufus" ? <Badge variant="secondary">Rufus observed</Badge> : null}
        </div>
        <div className="flex gap-2">
          <div className="line-clamp-2 flex-1 text-sm font-semibold leading-5">{product.title}</div>
          {product.url ? (
            <a
              href={product.url}
              target="_blank"
              rel="noreferrer"
              className="mt-0.5 text-muted-foreground transition-colors hover:text-primary"
              aria-label="Open product"
            >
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
        <div className="mt-3 flex flex-wrap gap-1.5">
          {rationale.map((item) => (
            <Badge key={item} variant="outline">
              {item}
            </Badge>
          ))}
        </div>
      </div>
    </div>
  );
}

function ChatProductCard({ product, index }: { product: RankedProduct; index: number }) {
  const rationale = productRationale(product);

  return (
    <div className="grid grid-cols-[76px_1fr] gap-3 rounded-lg border bg-white p-3 shadow-sm">
      <div className="relative aspect-square overflow-hidden rounded-md border bg-white">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={productImage(product)} alt="" className="h-full w-full object-contain p-1.5" />
      </div>
      <div className="min-w-0">
        <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
          <Badge variant="outline">#{index + 1}</Badge>
          <Badge>{product.score.toFixed(2)}</Badge>
          {product.source === "rufus" ? <Badge variant="secondary">Rufus observed</Badge> : null}
        </div>
        <div className="flex gap-2">
          <div className="line-clamp-2 flex-1 text-sm font-semibold leading-5">{product.title}</div>
          {product.url ? (
            <a
              href={product.url}
              target="_blank"
              rel="noreferrer"
              className="mt-0.5 text-muted-foreground transition-colors hover:text-primary"
              aria-label="Open product"
            >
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
        {product.rufus_reason ? (
          <p className="mt-2 line-clamp-2 text-xs leading-5 text-muted-foreground">{product.rufus_reason}</p>
        ) : null}
        <div className="mt-2 flex flex-wrap gap-1.5">
          {rationale.slice(0, 3).map((item) => (
            <Badge key={item} variant="outline">
              {item}
            </Badge>
          ))}
        </div>
      </div>
    </div>
  );
}

function EvidencePanel({ evidence }: { evidence: EvidenceResponse | null }) {
  const scores = evidence?.rufus.eval?.scores || {};
  const scoreRows = [
    ["Overall", scores.overall],
    ["Brand", scores.brand_overlap],
    ["Form", scores.form_overlap],
    ["Signals", scores.signal_match],
  ] as const;

  if (!evidence) {
    return (
      <Card className="h-full">
        <CardContent className="flex h-full min-h-[420px] items-center justify-center p-8 text-center text-sm text-muted-foreground">
          Ask a question to see the ranked products, Rufus comparison, and scoring rationale.
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="grid gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Search className="size-4 text-primary" />
            Evidence
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {evidence.ranked_products.slice(0, 4).map((product, index) => (
            <ProductCard key={`${product.asin}-${index}`} product={product} index={index} />
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="size-4 text-primary" />
            Rufus Comparison
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <div className="text-xs font-medium uppercase text-muted-foreground">Closest benchmark query</div>
            <div className="mt-1 text-sm font-semibold">{evidence.rufus.question}</div>
          </div>

          <div className="rounded-md border bg-muted/40 p-3 text-sm leading-6 text-muted-foreground">
            The evidence cards show why each product was selected in plain language. The detailed numeric ranker still runs
            underneath, but the UI surfaces only the useful explanation.
          </div>

          <div className="grid gap-2">
            {scoreRows.map(([label, value]) => (
              <div key={label} className="grid grid-cols-[72px_1fr_42px] items-center gap-2 text-xs">
                <span className="text-muted-foreground">{label}</span>
                <div className="h-2 rounded-sm bg-muted">
                  <div className="h-full rounded-sm bg-primary" style={{ width: scorePct(Number(value || 0)) }} />
                </div>
                <span className="text-right tabular-nums">{scorePct(Number(value || 0))}</span>
              </div>
            ))}
          </div>

          <div>
            <div className="text-xs font-medium uppercase text-muted-foreground">How Rufus answered</div>
            <p className="mt-2 line-clamp-[9] text-sm leading-6 text-muted-foreground">
              {evidence.rufus.rufus_answer}
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export default function Home() {
  const [input, setInput] = useState("");
  const [evidence, setEvidence] = useState<EvidenceResponse | null>(null);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const { messages, sendMessage, status, error } = useChat({
    transport: new DefaultChatTransport({ api: "/api/chat" }),
  });

  const isLoading = status === "submitted" || status === "streaming" || evidenceLoading;
  const hasMessages = messages.length > 0;
  const messagesRef = useRef<HTMLDivElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  async function loadEvidence(query: string) {
    setEvidenceLoading(true);
    setEvidenceError(null);
    try {
      const response = await fetch("/api/evidence", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, limit: 5 }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Failed to load evidence");
      setEvidence(payload);
    } catch (err) {
      setEvidenceError(err instanceof Error ? err.message : "Evidence failed");
    } finally {
      setEvidenceLoading(false);
    }
  }

  async function ask(query: string) {
    const trimmed = query.trim();
    if (!trimmed) return;
    setInput("");
    await loadEvidence(trimmed);
    await sendMessage({ text: trimmed });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    ask(input);
  }

  const latestQuery = useMemo(() => {
    return [...messages].reverse().find((message) => message.role === "user");
  }, [messages]);

  const latestAssistantId = useMemo(() => {
    return [...messages].reverse().find((message) => message.role === "assistant")?.id;
  }, [messages]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, status, evidence]);

  useEffect(() => {
    if (status !== "streaming" && status !== "submitted") return;
    const interval = window.setInterval(() => {
      bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }, 250);
    return () => window.clearInterval(interval);
  }, [status]);

  return (
    <main className="min-h-screen bg-[#f7faf9]">
      <header className="border-b bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <Image src="/rufus_logo.svg" alt="Rufus" width={40} height={34} className="h-9 w-auto" />
            <div>
              <h1 className="text-lg font-semibold tracking-tight">Rufus Twin</h1>
              <p className="text-xs text-muted-foreground">Magnesium shopping assistant demo</p>
            </div>
          </div>
          <div className="hidden items-center gap-2 sm:flex">
            <Badge variant="outline">50-query benchmark</Badge>
            <Badge variant="outline">Rufus-style ranker</Badge>
            <Button asChild size="sm">
              <Link href="/audit">Audit listing</Link>
            </Button>
          </div>
        </div>
      </header>

      <div className="mx-auto grid max-w-7xl gap-4 px-4 py-4 sm:px-6 lg:grid-cols-2 lg:px-8">
        <section className="flex h-[calc(100vh-112px)] min-h-[620px] flex-col overflow-hidden rounded-lg border bg-white shadow-sm">
          <div className="shrink-0 border-b p-4">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Bot className="size-4 text-primary" />
              Chat
            </div>
          </div>

          <div ref={messagesRef} className="min-h-0 flex-1 scroll-smooth overflow-y-auto p-4">
            {!hasMessages ? (
              <div className="flex h-full min-h-[420px] flex-col items-center justify-center text-center">
                <div className="mb-4 flex size-12 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                  <Sparkles className="size-5" />
                </div>
                <h2 className="text-xl font-semibold">Ask a shopper question</h2>
                <p className="mt-2 max-w-md text-sm leading-6 text-muted-foreground">
                  The assistant uses the deterministic Rufus twin for retrieval, then formats the answer with a mini OpenAI model.
                </p>
                <div className="mt-6 flex max-w-xl flex-wrap justify-center gap-2">
                  {examples.map((example) => (
                    <Button key={example} variant="outline" size="sm" onClick={() => ask(example)}>
                      {example}
                    </Button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-5">
                {messages.map((message) => (
                  <div key={message.id} className={message.role === "user" ? "flex justify-end" : "flex justify-start"}>
                    <div
                      className={
                        message.role === "user"
                          ? "max-w-[78%] rounded-lg bg-primary px-4 py-3 text-sm text-primary-foreground"
                          : "max-w-[92%] rounded-lg border bg-[#fbfdfc] px-4 py-3 text-sm shadow-sm"
                      }
                    >
                      <MessageText parts={message.parts as Array<{ type: string; text?: string }>} />
                      {message.id === latestAssistantId && evidence?.ranked_products?.length ? (
                        <div className="mt-4 border-t pt-4">
                          <div className="mb-2 text-xs font-semibold uppercase tracking-normal text-muted-foreground">
                            Product cards
                          </div>
                          <div className="grid gap-2">
                            {evidence.ranked_products.slice(0, 3).map((product, index) => (
                              <ChatProductCard key={`${product.asin}-chat-${index}`} product={product} index={index} />
                            ))}
                          </div>
                        </div>
                      ) : null}
                    </div>
                  </div>
                ))}
                {status === "streaming" ? (
                  <div className="flex items-center gap-2 text-sm text-muted-foreground">
                    <Loader2 className="size-4 animate-spin" />
                    Writing answer
                  </div>
                ) : null}
                {error ? <div className="rounded-md border border-destructive/30 bg-destructive/10 p-3 text-sm">{error.message}</div> : null}
                <div ref={bottomRef} />
              </div>
            )}
          </div>

          <form onSubmit={submit} className="shrink-0 border-t bg-white p-3">
            <div className="flex items-end gap-2 rounded-lg border bg-white p-2 shadow-sm">
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                rows={1}
                className="max-h-32 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 text-sm outline-none placeholder:text-muted-foreground"
                placeholder="Ask about magnesium supplements..."
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    ask(input);
                  }
                }}
              />
              <Button type="submit" size="icon" disabled={isLoading || !input.trim()}>
                {isLoading ? <Loader2 className="animate-spin" /> : <ArrowUp />}
              </Button>
            </div>
          </form>
        </section>

        <aside className="min-h-[calc(100vh-112px)] overflow-y-auto">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold">Evidence for response</h2>
              <p className="text-xs text-muted-foreground">
                {latestQuery ? "Ranked products, Rufus comparison, and rationale." : "Waiting for first query."}
              </p>
            </div>
            {evidenceLoading ? <Loader2 className="size-4 animate-spin text-primary" /> : null}
          </div>
          {evidenceError ? <div className="mb-3 rounded-md border border-destructive/30 bg-destructive/10 p-3 text-sm">{evidenceError}</div> : null}
          <EvidencePanel evidence={evidence} />
        </aside>
      </div>
    </main>
  );
}
