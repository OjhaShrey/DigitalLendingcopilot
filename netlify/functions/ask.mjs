// POST /api/ask  { question }
// Retrieves the most relevant clauses, asks Claude to answer only from them,
// then checks every citation against what was retrieved.
import corpus from "../lib/corpus.mjs";
import { buildIndex, search, buildPrompt, checkCitations, SYSTEM_PROMPT, MIN_SCORE } from "../lib/rag.mjs";

const index = buildIndex(corpus);
const MODEL = process.env.CLAUDE_MODEL || "claude-haiku-5-5";
const VERSION = process.env.ANTHROPIC_VERSION || "2023-06-01";
const TOP_K = 6;

const json = (status, body) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json", "cache-control": "no-store" }
});

export default async (req) => {
  if (req.method !== "POST") return json(405, { error: "Use POST" });
  let question = "";
  try { question = String((await req.json()).question || "").trim(); } catch { return json(400, { error: "Send JSON: {question}" }); }
  if (!question) return json(400, { error: "Ask a question first." });
  if (question.length > 500) return json(400, { error: "Keep questions under 500 characters." });

  const t0 = Date.now();
  const hits = search(index, question, TOP_K);
  const trace = {
    retrieved: hits.map(h => ({ id: h.chunk.id, title: h.chunk.title, score: +h.score.toFixed(2) })),
    min_score: MIN_SCORE, model: MODEL
  };

  // Guardrail 1: weak retrieval -> don't call the model at all.
  if (!hits.length || hits[0].score < MIN_SCORE) {
    return json(200, { status: "not_covered", answer: null, trace: { ...trace, latency_ms: Date.now() - t0, skipped_llm: true } });
  }

  const key = process.env.ANTHROPIC_API_KEY;
  if (!key) return json(200, { status: "no_key", answer: null, trace: { ...trace, latency_ms: Date.now() - t0 } });

  const prompt = buildPrompt(question, hits);
  let data;
  try {
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "x-api-key": key, "anthropic-version": VERSION, "content-type": "application/json" },
      body: JSON.stringify({ model: MODEL, max_tokens: 700, system: SYSTEM_PROMPT, messages: [{ role: "user", content: prompt }] })
    });
    data = await r.json();
    if (!r.ok) return json(200, { status: "llm_error", answer: null, error: data?.error?.message || `HTTP ${r.status}`, trace: { ...trace, latency_ms: Date.now() - t0 } });
  } catch (e) {
    return json(200, { status: "llm_error", answer: null, error: String(e), trace: { ...trace, latency_ms: Date.now() - t0 } });
  }

  const answer = (data.content || []).filter(b => b.type === "text").map(b => b.text).join("\n").trim();
  const latency_ms = Date.now() - t0;
  const usage = { input_tokens: data.usage?.input_tokens, output_tokens: data.usage?.output_tokens };

  // Guardrail 2: model says the clauses don't cover it.
  if (/^NOT_COVERED:/i.test(answer)) {
    return json(200, { status: "not_covered", answer: answer.replace(/^NOT_COVERED:\s*/i, ""), trace: { ...trace, prompt, latency_ms, usage } });
  }
  // Guardrail 3: every citation must point at a retrieved clause.
  const cites = checkCitations(answer, hits);
  return json(200, {
    status: cites.grounded ? "answered" : "unverified",
    answer, citations: cites,
    trace: { ...trace, prompt, latency_ms, usage }
  });
};

export const config = { path: "/api/ask" };
