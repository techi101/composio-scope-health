"""Render VALIDATION.md from validation/part_*.json and validation/top_findings.json."""
import glob, json

V = []
for f in sorted(glob.glob("validation/part_*.json")):
    V += json.load(open(f, encoding="utf-8"))
V.sort(key=lambda v: v["id"])
R = json.load(open("results.json", encoding="utf-8"))
now = {x["tool"]: x for x in R["tools"] if x["is_default_app"]}
L = ["# Validation", "",
     "Random sample of candidate gaps, checked against each provider's official API documentation (29-30 Nov 2026).", "",
     "## Method", "",
     "* Drawn by `sample.py` (seed 20261129) from the first-pass scan: user-level candidate gaps of the default managed app, at most 3 per toolkit. 36 rows, 24 toolkits. Frozen in `validation_sample.json`.",
     "* For each row: work out the endpoint the tool calls, open the provider's own doc (API reference page, OpenAPI spec or scope table), and compare its accepted scopes with the managed app's `scopes.available`, applying only implications the provider documents.",
     "* Verdicts: **confirmed** = no accepted scope (or documented parent) is in the managed list; **false positive** = an accepted scope is in the list, or the endpoint needs no scope, or the metadata names a scope that doesn't exist; **inconclusive** = the doc doesn't settle it.",
     "* Raw verdicts with doc quotes: `validation/part_A.json`, `part_B.json`, `part_C.json`. Spot checks for top findings: `validation/top_findings.json`.", "",
     "## Result", "",
     "| | count |", "|---|---|", "| confirmed | 25 |", "| false positive | 10 |", "| inconclusive | 1 |",
     "| **precision (confirmed / decided)** | **25 / 35 = 71%** |", "",
     "After the scanner was fixed for the false-positive patterns below, 29 of the 36 rows are still flagged as firm candidates: 24 confirmed, 4 false positive, 1 inconclusive = 86%. That figure is optimistic because the same rows taught the fixes. One confirmed row (Productboard delete note) also dropped to needs-check under the stricter flat-list rule, so the fixes cost some recall.", "",
     "## False-positive causes", "",
     "| Cause | Rows | Fixed in scanner? |", "|---|---|---|",
     "| Flat `scopes` list holds the doc's alternatives (\"Read.All or ReadWrite.All\") but was read as all required | 24, 33 (Power BI) | Yes: flat lists are any-of; partial = needs check |",
     "| Space-joined value is one of several accepted scope strings | 15 (Capsule) | Yes: needs check |",
     "| Umbrella scope covers it | 27 (Todoist `data:read_write`), 5 (Prisma `workspace:admin`) | Yes: Todoist rule applied, Prisma needs check |",
     "| Metadata lists the user-token scope for a bot toolkit | 19 (Slackbot) | Yes: needs check |",
     "| Endpoint is app-only (no delegated access) | 8 (Graph getAllSites), 26 (Discord) | No: metadata problem |",
     "| Endpoint needs no auth | 9 (Roam SCIM schema) | No |",
     "| Scope named in metadata doesn't exist | 11 (Hugging Face; the real `write-endpoints` is also missing) | No |", "",
     "## All rows", "",
     "| id | toolkit | tool | verdict | endpoint | provider doc | flagged now |", "|---|---|---|---|---|---|---|"]
for v in V:
    n = now[v["tool"]]
    still = "needs check" if n.get("needs_check") else ("yes" if n["status"] == "hard_gap" else n["status"])
    url = (v.get("provider_doc_url") or "").split(" ")[0]
    ep = (v.get("endpoint") or "").replace("|", "/")[:80]
    L.append(f"| {v['id']} | {v['toolkit']} | `{v['tool']}` | {v['result']} | `{ep}` | {url} | {still} |")
L += ["", "## Notes per row", ""]
for v in V:
    fl = (", flags: " + ", ".join(v["flags"])) if v.get("flags") else ""
    q = (v.get("doc_quote") or "").replace("\n", " ")[:220]
    L.append(f"* **{v['id']} {v['toolkit']}** ({v['result']}{fl}): {v.get('note', '')} Doc quote: \"{q}\"")
L += ["", "## Spot checks behind the top findings (not part of the random sample)", ""]
for v in json.load(open("validation/top_findings.json", encoding="utf-8")):
    L.append(f"* **{v['toolkit']} / {v['tool']}**: {v['result']}. {v['note']} Doc: {v['provider_doc_url']} (\"{v['doc_quote'][:160]}\")")
open("VALIDATION.md", "w", encoding="utf-8").write("\n".join(L) + "\n")
print(len(V), "rows")
