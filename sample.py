"""Draw the validation sample: random candidate gaps (user tier, not needs_check) from the default managed app,
stratified so no toolkit gives more than 3 rows. Seed fixed for reproducibility."""
import json, random, glob, os, sys
if os.path.exists("validation_sample.json") and "--redraw" not in sys.argv:
    sys.exit("sample frozen; pass --redraw to draw again")
R = json.load(open("results.json", encoding="utf-8"))
desc = {}
for f in glob.glob("raw/tools/*.json"):
    for t in json.load(open(f, encoding="utf-8")).get("items", []):
        desc[t["slug"]] = (t.get("description") or "")[:400]
rows = [r for r in R["tools"] if r["status"] == "hard_gap" and r.get("is_default_app") and r.get("tier") == "user" and not r.get("needs_check")]
rng = random.Random(20261129)
rng.shuffle(rows)
pick, per = [], {}
for r in rows:
    if per.get(r["toolkit"], 0) >= 3:
        continue
    per[r["toolkit"]] = per.get(r["toolkit"], 0) + 1
    pick.append({"id": len(pick) + 1, "toolkit": r["toolkit"], "tool": r["tool"], "tool_name": r["tool_name"],
                 "description": desc.get(r["tool"], ""), "requirements": r["requirements"], "missing": r["missing"],
                 "managed_app_scopes": next(t["available_scopes"] or t["default_scopes"] for t in R["toolkits"] if t["toolkit"] == r["toolkit"] and t.get("is_default_app")),
                 "result": None, "endpoint": None, "provider_doc_url": None, "note": None})
    if len(pick) >= 36:
        break
json.dump(pick, open("validation_sample.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(len(pick), "rows from", len(per), "toolkits:", sorted(per))
