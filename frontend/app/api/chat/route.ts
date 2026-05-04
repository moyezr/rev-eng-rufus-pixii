import { openai } from "@ai-sdk/openai";
import { convertToModelMessages, streamText, type UIMessage } from "ai";

import { getEvidence } from "@/lib/server/twin";

export const maxDuration = 30;

function textFromLastUserMessage(messages: UIMessage[]) {
  const last = [...messages].reverse().find((message) => message.role === "user");
  if (!last) return "";
  return last.parts
    .map((part) => (part.type === "text" ? part.text : ""))
    .join(" ")
    .trim();
}

export async function POST(request: Request) {
  const { messages } = (await request.json()) as { messages: UIMessage[] };
  const query = textFromLastUserMessage(messages);
  const evidence = query ? await getEvidence(query, 5) : null;

  const modelName = process.env.OPENAI_MODEL || "gpt-4o-mini";
  const result = streamText({
    model: openai(modelName),
    system: [
      "You are a polished shopping assistant demoing a narrow Amazon Rufus twin for magnesium supplements.",
      "Answer in clean, readable Markdown.",
      "Use short sections, bold product names, and bullets.",
      "Do not invent products. Use the provided ranked products and rationale.",
      "The UI renders product cards separately, so keep product prose concise: product name plus one short reason is enough.",
      "Do not include raw URLs or 'View on Amazon' links in the prose; the UI product cards handle links.",
      "Do not use emojis.",
      "For safety-sensitive questions, clearly say this is not medical advice and recommend consulting a healthcare professional.",
      "Keep the answer useful and modern. Avoid overexplaining the system.",
      evidence
        ? `Twin retrieval context:\n${JSON.stringify(
            {
              query: evidence.query,
              deterministic_answer: evidence.answer,
              products: evidence.ranked_products.slice(0, 5),
              closest_rufus_question: evidence.rufus.question,
              closest_rufus_answer: evidence.rufus.rufus_answer,
            },
            null,
            2,
          )}`
        : "",
    ].join("\n\n"),
    messages: await convertToModelMessages(messages),
  });

  return result.toUIMessageStreamResponse();
}
