"""Write site/data.json (schema: site_shell/SCHEMA.md) from ranking.json, results.json and validation/*.json."""
import glob, json, os, shutil
from collections import Counter

import report

ROOT = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(ROOT, "ranking.json"), encoding="utf-8"))
R = report.R
VAL, TOP = report.VAL, report.TOPCHK
S = K["summary"]
V = S["validation"]
post = V["after_rule_fixes"]

by_tk = {}
for v in VAL + TOP:
    by_tk.setdefault(v["toolkit"], []).append(v)

def short(x):
    return x.replace("https://www.googleapis.com/auth/", "").replace("https://analysis.windows.net/powerbi/api/", "")


def shorten_risk(n):
    first = n.split("; ")[0]
    first = first.replace("delegated admin consent = Yes (a tenant admin must approve)", "needs tenant admin consent").replace("delegated admin consent = No (users can consent)", "users can consent").replace("no provider review step found in the provider docs we read (not exhaustive)", "no provider review step found")
    more = len(n.split("; ")) - 1
    return first + (f" (+{more} more in FINDINGS)" if more else "")


gaps = []
for r in K["ranking"][:30]:
    vs = by_tk.get(r["toolkit"], [])
    conf = [v for v in vs if v["result"] == "confirmed"]
    fs = [st["scope"].lower() for st in r["fix_steps"][:3]]
    samp = {x["tool"]: x for x in report.SAMPLE.values()}
    conf.sort(key=lambda v: 0 if any(f in " ".join(samp.get(v["tool"], {}).get("missing", [])).lower() for f in fs) else 1)
    fps = [v for v in vs if v["result"] == "false_positive"]
    status = "confirmed" if conf else "candidate"
    steps = r["fix_steps"][:3]
    scopes = [s["scope"] for s in steps]
    doc = conf[0]["provider_doc_url"].split(" ")[0] if conf else report.SCOPE_DOCS.get(r["toolkit"], "")
    import re as _re
    label = ("Endpoint doc: " + _re.sub(r"https?://[^/]+", "", conf[0].get("endpoint") or "")[:70]) if conf else "Provider scope reference"
    pre = r["toolkit"].upper() + "_"
    first = [t for st in r["fix_steps"][:1] for t in st["tools"]]
    ordered = first + [t for t in r["firm_tools"] if t not in first]
    disp_tools = [t[len(pre):] if t.startswith(pre) else t for t in ordered]
    rk = report.risk(r["toolkit"], r["family"], scopes)
    note_bits = []
    if fps:
        note_bits.append(f"{len(fps)} sampled row(s) here were false positives")
    if r["basis"] == "auth_config_default":
        note_bits.append("managed scope list not published; compared with the auth config default")
    gaps.append({
        "toolkit": r["name"], "toolkit_slug": r["toolkit"], "toolkit_url": f"https://docs.composio.dev/toolkits/{r['toolkit']}",
        "tools_affected": r["firm_user_gaps"], "tools": disp_tools,
        "scopes_to_add": [f"{short(s['scope'])} (+{s['unblocks']} tools)" for s in steps],
        "status": status, "provider_doc_url": doc if doc.startswith("http") else report.SCOPE_DOCS.get(r["toolkit"], "https://docs.composio.dev/toolkits/managed-auth"),
        "provider_doc_label": label,
        "rereview_risk": {"level": rk["level"], "note": shorten_risk(rk["note"]) + (". " + "; ".join(note_bits) if note_bits else "")},
    })

outlook = next(r for r in K["ranking"] if r["toolkit"] == "outlook")
otk = next(t for t in R["toolkits"] if t["toolkit"] == "outlook")
step = outlook["fix_steps"][0]

val_items = []
for v in VAL:
    val_items.append({"toolkit": v["toolkit"], "tool": v["tool"], "result": v["result"] if v["result"] != "inconclusive" else "inconclusive",
                      "note": (v.get("endpoint") or "") + " | " + (v.get("note") or ""), "evidence_url": (v.get("provider_doc_url") or "").split(" ")[0]})

clean = [t for t in R["toolkits"] if t.get("is_default_app", True) and t["status"] == "clean"]
clean.sort(key=lambda t: -t["tools_with_scope_info"])

data = {
    "sample": False, "schema_version": 1, "generated_at": "2026-11-29",
    "title": "Which Composio managed-OAuth tools ask for scopes the managed app can't request",
    "summary": {
        "toolkits_scanned": S["managed_toolkits"], "tools_scanned": S["tools_total"],
        "candidate_gaps": S["candidate_gaps_user_firm"],
        "validation_sample_size": V["sample"], "confirmed_in_sample": V["confirmed"],
        "precision": V["precision_confirmed_over_decided"],
        "note": (f"{S['tools_with_scope_info']:,} of {S['tools_total']:,} tools declare scopes. Candidate gaps = user-level tools whose every "
                 f"accepted scope is missing from the managed app's scope list ({S['candidate_gaps_admin']} admin/enterprise-only and "
                 f"{S['needs_check']} needs-check rows are counted apart). Precision is the first pass on a random sample of {V['sample']} "
                 f"({V['confirmed']} confirmed, {V['false_positive']} false positive, {V['inconclusive']} inconclusive); after fixing the "
                 f"rules that caused false positives, {post['confirmed']} of {post['confirmed'] + post['false_positive']} still-flagged sampled rows are confirmed "
                 f"(optimistic, same sample). Supply: managed OAuth toolkits went from 127 (3 Nov 2026 snapshot) to 133 today; 182 user-OAuth toolkits are still bring-your-own."),
    },
    "gaps": gaps,
    "one_scope_fixes": {"toolkit": "Outlook", "scope": step["scope"], "tools": [t.replace("OUTLOOK_", "") for t in step["tools"]]},
    "worked_example": {
        "toolkit": "Outlook", "tool": "OUTLOOK_LIST_TODO_TASKS", "tool_url": "https://docs.composio.dev/toolkits/outlook",
        "endpoint": {"method": "GET", "path": "/me/todo/lists/{todoTaskListId}/tasks", "url": "https://learn.microsoft.com/en-us/graph/api/todotasklist-list-tasks?view=graph-rest-1.0"},
        "provider_doc": {"required_scopes": ["Tasks.Read", "Tasks.ReadWrite"], "url": "https://learn.microsoft.com/en-us/graph/api/todotasklist-list-tasks?view=graph-rest-1.0",
                         "label": "Microsoft Graph: List To Do tasks, Permissions", "quote": "Delegated (work or school account) | Tasks.Read | Tasks.ReadWrite"},
        "requested_scopes": otk["available_scopes"],
        "requested_scopes_source": "https://docs.composio.dev/reference/api-reference/toolkits/getToolkitsBySlug",
        "missing_scopes": ["Tasks.Read or Tasks.ReadWrite"],
        "consequence": "A user who connects Outlook through the managed app gets a token without any Tasks permission, so Graph answers this call with 403. "
                       f"Adding Tasks.ReadWrite (users can consent; no admin consent per Microsoft's permissions reference) unblocks {step['unblocks']} Outlook tools: 7 To Do and 3 Planner.",
        "note": "Composio's own metadata for this tool says the same: scope_requirements any_of [Tasks.Read, Tasks.ReadWrite]. The managed app's list was read from composio_managed_auth[].scopes.available (needs an API key).",
        "evidence_url": "https://learn.microsoft.com/en-us/graph/permissions-reference#tasksreadwrite",
    },
    "validation": {
        "summary": f"{V['confirmed']} confirmed, {V['false_positive']} false positive, {V['inconclusive']} inconclusive out of {V['sample']} random candidate rows across {V['toolkits_in_sample']} toolkits. "
                   f"First-pass precision {round(100 * V['precision_confirmed_over_decided'])}%. The false positives showed four fixable patterns (doc alternatives stored as 'all required', umbrella scopes, "
                   f"Slack bot vs user scopes, Capsule's space-joined values); after fixing them, {post['confirmed']}/{post['confirmed'] + post['false_positive']} of still-flagged sampled rows are confirmed. The other 4 false positives are metadata errors no rule can catch.",
        "method": "Rows drawn with a fixed seed (20261129), at most 3 per toolkit, from user-level candidate gaps of the default managed app. Each row: find the endpoint the tool calls, open the provider's own API doc, compare its accepted scopes with the managed app's list.",
        "sample_size": V["sample"], "confirmed": V["confirmed"], "false_positive": V["false_positive"], "inconclusive": V["inconclusive"],
        "precision": V["precision_confirmed_over_decided"], "items": val_items,
    },
    "checked_fine": [{"toolkit": t["name"], "tools_scanned": t["tools_with_scope_info"],
                      "note": "every tool's declared scopes are inside the managed app's list" + (" (compared with auth config default)" if t["basis"] == "auth_config_default" else ""),
                      "url": f"https://docs.composio.dev/toolkits/{t['toolkit']}"} for t in clean],
    "method": [
        "List the 133 toolkits with a Composio-managed OAuth scheme from docs.composio.dev/data/toolkits.json (field composioManagedAuthSchemes).",
        "For each, read the managed app's scope list: GET /api/v3/toolkits/{slug} -> composio_managed_auth[].scopes.available (13 toolkits publish none; their auth config default scopes are used and marked).",
        "Read every tool's declared needs: GET /api/v3/tools?toolkit_slug={slug}&toolkit_versions=latest -> scope_requirements (an all_of / any_of tree).",
        "Apply only provider-documented implication rules (Microsoft ReadWrite covers Read, GitHub admin:org > write:org > read:org, Zoho .ALL, ...). Plausible but undocumented rules only mark a row 'needs check'.",
        "A tool is a candidate gap when some requirement can't be met by any scope the managed app lists. Admin/enterprise-only scopes and needs-check rows are counted apart.",
        "Rank toolkits by candidate gaps; a greedy pass picks the fewest scopes to add and counts tools each one unblocks.",
        "Validate a random sample of 36 rows against the provider's official docs and report precision.",
    ],
    "limits": [
        "'Confirmed' in the table means at least one sampled tool of that toolkit was checked against the provider's doc and the gap held; the other tools in the count are candidates.",
        "Static check only. No connection was made and no tool was run: the read-only key can't create sessions, so the live consent screen was not seen.",
        "scopes.available is what Composio publishes for the managed app. If the app is registered with more scopes than it lists, some gaps are not real.",
        "Tool metadata can be wrong: 4 of 36 sampled rows were metadata errors (scope that doesn't exist, endpoint needing no auth, app-only endpoint).",
        f"{S['tool_status_counts'].get('no_info', 0):,} tools declare no scopes and 19 toolkits declare none at all (e.g. Twitch, Basecamp, ClickUp, Mailchimp); they could not be judged.",
        "9 toolkits (Asana, Box, Monday, Notion, Calendly, Cal, FreeAgent, Timely, YNAB) publish no managed scope list; scopes for several of these are set in the provider console, so they are 'unknown', not gaps.",
        "Intercom tools use permission display names, not scope ids, so they can't be compared.",
        "Read-only tools on public data (Hugging Face public repos, GitHub public orgs) can work without the scope; those gaps bite on private data.",
        "Adding a scope is not free: Microsoft *.All scopes often need tenant admin consent, Google sensitive/restricted scopes need re-verification (restricted ones a CASA assessment), Meta and LinkedIn need app review.",
    ],
    "sources": [
        {"label": "Composio toolkit catalog (toolkits.json)", "url": "https://docs.composio.dev/data/toolkits.json"},
        {"label": "Composio: Managed OAuth apps", "url": "https://docs.composio.dev/toolkits/managed-auth"},
        {"label": "Composio API: Get toolkit by slug", "url": "https://docs.composio.dev/reference/api-reference/toolkits/getToolkitsBySlug"},
        {"label": "Microsoft Graph permissions reference", "url": "https://learn.microsoft.com/en-us/graph/permissions-reference"},
        {"label": "Google: restricted scope verification", "url": "https://support.google.com/cloud/answer/13464321"},
        {"label": "Hugging Face OAuth scopes", "url": "https://huggingface.co/docs/hub/oauth#currently-supported-scopes"},
    ],
    "author": {"name": "Nitesh Kumar Yadav", "role": "Final-year B.Tech (ECE, AI & ML), NSUT. Independent work.",
               "links": []},
    "disclaimer": "Independent analysis by Nitesh Kumar Yadav from Composio's public docs and its read-only API. Not affiliated with or endorsed by Composio. Scan date 29 Nov 2026; numbers change as toolkits update.",
}
os.makedirs(os.path.join(ROOT, "site"), exist_ok=True)
json.dump(data, open(os.path.join(ROOT, "site", "data.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("gaps rows", len(gaps), "checked_fine", len(clean), "validation items", len(val_items))
for g in gaps[:12]:
    print(g["toolkit_slug"], g["tools_affected"], g["status"], g["scopes_to_add"], g["rereview_risk"]["level"])
