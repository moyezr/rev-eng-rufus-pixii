import { spawn } from "node:child_process";
import fs from "node:fs/promises";
import path from "node:path";

export const PROJECT_ROOT = path.resolve(process.cwd(), "..");
const PYTHON = path.join(PROJECT_ROOT, ".venv", "bin", "python");

export type TwinContext = {
  query: string;
  answer: string;
  ranked_products: Array<Record<string, unknown>>;
};

export async function runTwin(query: string, limit = 5): Promise<TwinContext> {
  return new Promise((resolve, reject) => {
    const child = spawn(PYTHON, ["scripts/ask_twin.py", query, "--limit", String(limit), "--json"], {
      cwd: PROJECT_ROOT,
      env: process.env,
    });
    let stdout = "";
    let stderr = "";

    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) {
        resolve(JSON.parse(stdout));
      } else {
        reject(new Error(stderr || `ask_twin.py exited with code ${code}`));
      }
    });
  });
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
  const [answersRaw, evalsRaw] = await Promise.all([
    fs.readFile(path.join(PROJECT_ROOT, "data", "rufus_answers.json"), "utf-8"),
    fs.readFile(path.join(PROJECT_ROOT, "data", "evals.json"), "utf-8"),
  ]);
  const answers = JSON.parse(answersRaw) as Array<Record<string, string>>;
  const evals = JSON.parse(evalsRaw).evals as Array<Record<string, unknown>>;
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
