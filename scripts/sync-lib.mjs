// Keeps the function's copies of the retrieval code and corpus in sync with public/.
// Runs as the Netlify build command, and after every ingest.
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";

mkdirSync("netlify/lib", { recursive: true });
writeFileSync("netlify/lib/rag.mjs", readFileSync("public/lib/rag.mjs", "utf8"));
const chunks = JSON.parse(readFileSync("public/data/chunks.json", "utf8"));
writeFileSync("netlify/lib/corpus.mjs", "export default " + JSON.stringify(chunks) + ";\n");
console.log(`Synced rag.mjs and ${chunks.length} chunks to netlify/lib`);
