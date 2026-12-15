import { readFileSync } from "node:fs";
import { buildIndex, search, MIN_SCORE } from "../public/lib/rag.mjs";
const chunks = JSON.parse(readFileSync("public/data/chunks.json"));
const evals = JSON.parse(readFileSync("public/data/evals.json"));
const idx = buildIndex(chunks);
const m = (e, id) => e.some(x => id === x || id.startsWith(x + "("));
let r1 = 0, r3 = 0, mrr = 0, n = 0, ref = 0, no = 0; const ins = [], outs = [];
for (const e of evals) {
  const h = search(idx, e.q, 6), ids = h.map(x => x.chunk.id), top = h[0]?.score || 0;
  if (e.type === "out") { no++; if (top < MIN_SCORE) ref++; outs.push(top); console.log("OUT", top.toFixed(2), ids.slice(0,2).join(","), "|", e.q); continue; }
  n++; ins.push(top); const j = ids.findIndex(id => m(e.expect, id));
  if (j === 0) r1++; if (j >= 0 && j < 3) r3++; if (j >= 0) mrr += 1 / (j + 1);
  if (j !== 0) console.log(j < 0 ? "MISS" : "rank" + (j + 1), top.toFixed(2), ids.slice(0, 3).join(","), "| want", e.expect.join(","), "|", e.q);
}
console.log(`R@1 ${(r1/n*100).toFixed(0)}%  R@3 ${(r3/n*100).toFixed(0)}%  MRR ${(mrr/n).toFixed(2)}  refused ${ref}/${no}  minIn ${Math.min(...ins).toFixed(2)} maxOut ${Math.max(...outs).toFixed(2)}`);
