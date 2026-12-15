"""Turn the RBI Digital Lending Directions PDF into clause-level chunks.

- Drops the red 'Withdrawn' watermark, page numbers and the index.
- Splits by paragraph (1-30) and sub-clause (i, ii, ...), keeping RBI's ids, e.g. 9(i), 8(iv).
- Attaches footnotes to the clause that references them, since several carry real rules
  (payment aggregators, co-lending, salary advances).
- Annex II (DLG illustrations) becomes its own chunk.
Usage: python3 scripts/ingest.py src/rbi-digital-lending-directions-2025.pdf
"""
import json, re, sys
import pdfplumber

PDF = sys.argv[1]
RED = lambda c: isinstance(c.get("non_stroking_color"), (list, tuple)) and len(c["non_stroking_color"]) == 3 and c["non_stroking_color"][0] > 0.9 and c["non_stroking_color"][1] < 0.2

body, notes = [], []
with pdfplumber.open(PDF) as pdf:
    for n, page in enumerate(pdf.pages, 1):
        clean = page.filter(lambda o: o.get("object_type") != "char" or not RED(o))
        b = clean.filter(lambda o: o.get("object_type") != "char" or o["size"] >= 11.5)
        f = clean.filter(lambda o: o.get("object_type") != "char" or 8.5 <= o["size"] < 10)
        mk = clean.filter(lambda o: o.get("object_type") != "char" or o["size"] < 8.5 or 11.5 <= o["size"])
        # body text with footnote markers rendered as {fn:N}
        words = mk.extract_words(extra_attrs=["size"], keep_blank_chars=False, use_text_flow=True)
        lines, cur, top = [], [], None
        for w in words:
            if top is not None and abs(w["top"] - top) > 4 and w["size"] >= 11.5:
                lines.append(" ".join(cur)); cur = []
            if w["size"] < 8.5:
                cur.append("{fn:%s}" % w["text"])
            else:
                cur.append(w["text"]); top = w["top"]
        if cur: lines.append(" ".join(cur))
        for l in lines:
            l = l.replace(" {fn", "{fn").strip()
            if re.fullmatch(r"\d{1,2}", l): continue   # page number
            body.append((n, l))
        ft = f.extract_text() or ""
        if ft.strip(): notes.append((n, ft))

text = "\n".join(l for n, l in body if n >= 3)
text = text[text.index("Chapter I: Preliminary"):]
annex_at = text.find("Annex I: Data to be submitted")
main, annex = text[:annex_at], text[annex_at:]

# footnotes: "N <text>" blocks
fn = {}
for _, t in notes:
    t = t.replace("\n", " ")
    for m in re.finditer(r"(?:^|\s)(\d{1,2}) ((?:(?!\s\d{1,2} [A-Z]).)+)", t):
        fn.setdefault(m.group(1), m.group(2).strip())

CH = re.compile(r"^Chapter ([IVX]+): (.+)$")
PARA = re.compile(r"^(\d{1,2})\. ?([A-Z].{2,90})$")
SUB = re.compile(r"^([ivx]{1,4})\. (.+)$")
chunks, chapter, ctitle, para, ptitle, cur = [], "", "", None, "", None

def flush():
    global cur
    if cur and cur["text"].strip():
        t = re.sub(r"\s+", " ", cur["text"]).strip()
        t = re.sub(r"([a-z])- ([a-z])", r"\1-\2", re.sub(r"\{fn:\d+\}", "", t)).replace(" .", ".")
        cur["text"] = t
        chunks.append(cur)
    cur = None

for line in main.split("\n"):
    m = CH.match(line)
    if m: flush(); chapter, ctitle = m.group(1), m.group(2).strip(); continue
    m = PARA.match(line)
    if m and (para is None or int(m.group(1)) == int(para) + 1):
        flush(); para, ptitle = m.group(1), m.group(2).strip()
        cur = {"id": para, "para": para, "title": ptitle, "chapter": chapter, "chapter_title": ctitle, "text": ""}
        continue
    m = SUB.match(line)
    if m and para:
        flush()
        cur = {"id": f"{para}({m.group(1)})", "para": para, "title": ptitle, "chapter": chapter, "chapter_title": ctitle, "text": m.group(2) + " "}
        continue
    if cur is None and para:
        cur = {"id": para, "para": para, "title": ptitle, "chapter": chapter, "chapter_title": ctitle, "text": ""}
    if cur is not None: cur["text"] += line + " "
flush()

# Sub-clauses (a, b, c) stay inside their parent; a lead-in paragraph with no own text is merged forward.
out = []
for c in chunks:
    if out and out[-1]["id"] == c["id"]:
        out[-1]["text"] += " " + c["text"]
    else:
        out.append(c)

a2 = annex.find("Annex II: Illustrations"); a3 = annex.find("Annex III:")
out.append({"id": "A2", "para": "A2", "title": "Annex II: Illustrations of DLG cover", "chapter": "Annex", "chapter_title": "Annexes",
            "text": re.sub(r"\s+", " ", re.sub(r"\{fn:\d+\}", "", annex[a2:a3])).replace("Annex II: Illustrations", "").strip()})
out.append({"id": "A3", "para": "A3", "title": "Annex III: Circulars repealed", "chapter": "Annex", "chapter_title": "Annexes",
            "text": re.sub(r"\s+", " ", annex[a3:]).replace("Annex III: List of circulars to be repealed with the issuance of these Directions", "").strip()})
out.append({"id": "A1", "para": "A1", "title": "Annex I: Data to be submitted on the CIMS portal", "chapter": "Annex", "chapter_title": "Annexes",
            "text": "For each DLA, the RE reports: name of the DLA; owner (self-owned or name of the LSP); where it is available (website or app store); link to the DLA; name, email, telephone and mobile of the grievance redressal officer; and website of the RE. Each DLA is a separate line item, and each app store listing is reported separately with its own link."})

# Footnotes that carry rules (not just cross-references), attached to the clause citing them.
FOOTNOTES = {
  "4(v)": ("1", "While entities offering only Payment Aggregator (PA) services in terms of the extant instructions issued by RBI shall remain out of the ambit of these Directions, any PA also performing the role of an LSP shall comply with these Directions."),
  "9(i)": ("6, 7", "Co-lending arrangements shall be governed by the extant instructions, as amended from time to time. This shall also cover co-lending arrangements between REs for non-PSL loans subject to the condition that no third party other than the REs in a co-lending transaction shall have direct or indirect control over the flow of funds at any point of time. Advances against salary, where the loan is disbursed directly to the bank account of the borrower but the repayment is from the corporate employer, can be allowed subject to the condition that the loan is repaid by the corporate employer by deducting the amount from the borrower's salary. It must, however, be ensured that LSPs do not have any control over the flow of funds directly or indirectly in such transactions and that repayment is directly from the bank account of the employer to the RE."),
  "29(i)": ("12", "Card-issuers shall ensure complete transparency in the conversion of credit card transactions to Equated Monthly Instalments (EMIs) by clearly indicating the principal, interest and upfront discount provided by the merchant/card-issuer (to make it no cost), prior to the conversion. The same shall also be separately indicated in the credit card bill/statement. EMI conversion with interest component shall not be camouflaged as zero-interest/no-cost EMI."),
}
for c in out:
    if c["id"] in FOOTNOTES:
        n, t = FOOTNOTES[c["id"]]
        c["text"] += f" [Footnote {n}: {t}]"

json.dump(out, open("public/data/chunks.json", "w"), ensure_ascii=False, indent=1)
print(len(out), "chunks;", len(fn), "footnotes")

