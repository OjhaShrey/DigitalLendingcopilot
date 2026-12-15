# Lending Compliance Copilot

A RAG chatbot that answers questions about the **RBI (Digital Lending) Directions, 2025**, using only the text of the Directions and citing the exact paragraph for every claim.

Built by [Shrey Ojha](https://www.linkedin.com/in/shrey-ojha/).

> Source note: the Directions are dated May 8, 2025. RBI has since marked them withdrawn and moved the rules into entity-wise Credit Facilities Directions (for NBFCs, dated November 28, 2025). This demo answers from the May 2025 text. It is not legal advice.

## What it does

- **Ask:** answers in 2–5 sentences with clickable paragraph citations, like `[9(ii)]`.
- **How it answered:** shows the clauses retrieved, their scores, the prompt sent to Claude, latency and tokens.
- **Guardrails:** refuses off-topic questions before calling Claude, has Claude reply `NOT_COVERED` when the clauses don't answer, and flags any citation that wasn't retrieved.
- **Evals:** 38 in-scope questions with expected paragraphs and 6 it should refuse. The retrieval eval runs free in the browser. The answer eval calls Claude for each question.

## How it works

```
PDF ──ingest.py──> 97 clause chunks ──BM25 + abbreviation expansion──> top 6
   ──score < 6? → "not covered" (no model call)
   ──Claude (Haiku) answers only from the clauses, cites ids
   ──citation check → "grounded" or "unverified"
```

| Retrieval (dev set) | Score |
|---|---|
| Right clause ranked first | 87% |
| Right clause in top 3 | 95% |
| Mean reciprocal rank | 0.91 |
| Off-topic refused before Claude | 5 of 6 |

The eval set was also used to tune the search, so these scores are optimistic.

## Project layout

```
public/index.html          the app (Ask, Evals, How it works)
public/lib/rag.mjs         retrieval, prompt and citation check (shared)
public/data/chunks.json    the Directions, one chunk per clause
public/data/evals.json     the test set
netlify/functions/ask.mjs  POST /api/ask, calls the Claude API
scripts/ingest.py          PDF → chunks.json
scripts/sync-lib.mjs       copies rag.mjs and chunks into netlify/lib (Netlify build command)
scripts/eval-retrieval.mjs retrieval eval from the command line
src/                       the source PDF
```

## Deploy on Netlify

1. Push this folder to a GitHub repository.
2. In Netlify: **Add new project → Import an existing project → GitHub**, and pick the repository. The build settings come from `netlify.toml`.
3. In **Project configuration → Environment variables**, add `ANTHROPIC_API_KEY` with your key from console.anthropic.com. Optional: `CLAUDE_MODEL` (default `claude-haiku-5-5`).
4. Redeploy. Without a key, the app still works and shows the most relevant clauses.

## Run locally

```
npm install -g netlify-cli
netlify dev
```

## Re-ingest a new PDF

```
pip install pdfplumber
python3 scripts/ingest.py src/<file>.pdf
node scripts/sync-lib.mjs
node scripts/eval-retrieval.mjs
```
