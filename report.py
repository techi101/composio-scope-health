"""Build the ranking, VALIDATION numbers and site/data.json from results.json + validation/*.json.
No network. Run after scan.py."""
import glob, json, os, re
from collections import Counter

import scan  # reuse clause logic

ROOT = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(ROOT, "results.json"), encoding="utf-8"))
SAMPLE = {r["id"]: r for r in json.load(open(os.path.join(ROOT, "validation_sample.json"), encoding="utf-8"))}
VAL = []
for f in sorted(glob.glob(os.path.join(ROOT, "validation", "part_*.json"))):
    VAL += json.load(open(f, encoding="utf-8"))
VAL = sorted({v["id"]: v for v in VAL}.values(), key=lambda v: v["id"])
TOPCHK = json.load(open(os.path.join(ROOT, "validation", "top_findings.json"), encoding="utf-8")) if os.path.exists(os.path.join(ROOT, "validation", "top_findings.json")) else []

# ------------------------------------------------------------------ provider doc pages (scope reference per toolkit)
SCOPE_DOCS = {
    "outlook": "https://learn.microsoft.com/en-us/graph/permissions-reference",
    "microsoft_365": "https://learn.microsoft.com/en-us/graph/permissions-reference",
    "microsoft_teams": "https://learn.microsoft.com/en-us/graph/permissions-reference",
    "microsoft_power_bi": "https://learn.microsoft.com/en-us/rest/api/power-bi/",
    "github": "https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps",
    "hubspot": "https://developers.hubspot.com/docs/apps/legacy-apps/authentication/scopes",
    "hugging_face": "https://huggingface.co/docs/hub/oauth",
    "attio": "https://docs.attio.com/rest-api/guides/authentication",
    "todoist": "https://developer.todoist.com/guides/#authorization",
    "google_classroom": "https://developers.google.com/workspace/classroom/guides/auth",
    "googlesuper": "https://developers.google.com/identity/protocols/oauth2/scopes",
    "zoom": "https://developers.zoom.us/docs/integrations/oauth-scopes-granular/",
    "figma": "https://developers.figma.com/docs/rest-api/scopes/",
    "slack": "https://docs.slack.dev/reference/scopes/",
    "slackbot": "https://docs.slack.dev/reference/scopes/",
    "reddit": "https://www.reddit.com/dev/api/oauth",
    "dropbox": "https://docs.dropboxapi.com/dropbox-api/docs/oauth",
    "discord": "https://docs.discord.com/developers/topics/oauth2",
    "greenhouse": "https://harvestdocs.greenhouse.io/",
    "bitbucket": "https://developer.atlassian.com/cloud/bitbucket/rest/intro/",
    "confluence": "https://developer.atlassian.com/cloud/confluence/scopes-for-oauth-2-3LO-and-forge-apps/",
    "jira": "https://developer.atlassian.com/cloud/jira/platform/scopes-for-oauth-2-3LO-and-forge-apps/",
    "crowdin": "https://developer.crowdin.com/api/v2/",
    "metaads": "https://developers.facebook.com/docs/permissions/",
    "facebook": "https://developers.facebook.com/docs/permissions/",
    "productboard": "https://developer.productboard.com/",
    "capsule_crm": "https://developer.capsulecrm.com/v2/overview/authentication",
    "sentry": "https://docs.sentry.io/api/permissions/",
    "dub": "https://dub.co/docs/integrations/quickstart",
    "quickbooks": "https://developer.intuit.com/app/developer/qbo/docs/learn/scopes",
    "stripe": "https://docs.stripe.com/connect/oauth-reference",
    "prisma": "https://www.prisma.io/docs/postgres/introduction/management-api",
    "webex": "https://developer.webex.com/docs/integrations#scopes",
    "gong": "https://gong.app.gong.io/settings/api/documentation",
    "linkedin": "https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access",
}

# ------------------------------------------------------------------ re-review risk
GRAPH_MD = os.path.join(ROOT, "raw", "docs", "graph_perms.md")
GRAPH = open(GRAPH_MD, encoding="utf-8").read() if os.path.exists(GRAPH_MD) else ""


def graph_admin_consent(perm):
    m = re.search(r"^### " + re.escape(perm) + r"\s*$([\s\S]{0,1500}?)^\| AdminConsentRequired \| ([^|]+)\| ([^|]+)\|", GRAPH, re.M | re.I)
    return m.group(3).strip() if m else None


G_RESTRICTED = {"https://mail.google.com/", "gmail.readonly", "gmail.compose", "gmail.insert", "gmail.modify", "gmail.metadata",
                "gmail.settings.basic", "gmail.settings.sharing", "drive", "drive.readonly", "drive.metadata", "drive.metadata.readonly",
                "drive.activity", "drive.activity.readonly", "drive.meet.readonly", "drive.scripts"}
G_SENSITIVE = {"gmail.send", "documents", "documents.readonly", "spreadsheets", "spreadsheets.readonly", "presentations", "presentations.readonly", "drive.apps.readonly"}


def risk(toolkit, fam, scopes):
    notes, level = [], "low"
    order = {"none": 0, "low": 1, "medium": 2, "high": 3}
    def bump(l):
        nonlocal level
        if order[l] > order[level]:
            level = l
    for s in scopes:
        if fam == "microsoft" and toolkit != "microsoft_power_bi":
            ac = graph_admin_consent(s.split("/")[-1])
            if ac == "Yes":
                bump("medium"); notes.append(f"{s}: delegated admin consent = Yes (a tenant admin must approve)")
            elif ac == "No":
                notes.append(f"{s}: delegated admin consent = No (users can consent)")
        elif fam == "google":
            short = s.replace("https://www.googleapis.com/auth/", "")
            if s in G_RESTRICTED or short in G_RESTRICTED:
                bump("high"); notes.append(f"{short}: Google restricted scope (re-verification + CASA assessment)")
            elif short in G_SENSITIVE:
                bump("medium"); notes.append(f"{short}: Google sensitive scope (verification re-review)")
            else:
                bump("medium"); notes.append(f"{short}: class not listed on Google's page; any new sensitive scope means re-verification")
        elif toolkit in ("metaads", "facebook", "instagram", "whatsapp"):
            bump("high"); notes.append(f"{s}: Meta App Review / advanced access needed")
        elif toolkit in ("slack", "slackbot"):
            bump("medium"); notes.append(f"{s}: Slack Marketplace re-review if the app is listed")
        elif toolkit == "linkedin":
            bump("high"); notes.append(f"{s}: LinkedIn partner program product access")
    if not notes:
        notes.append("no provider review step found in the provider docs we read (not exhaustive)")
    return {"level": level, "note": "; ".join(notes)}


# ------------------------------------------------------------------ ranking
def tk_default_rows():
    return [t for t in R["toolkits"] if t.get("is_default_app", True)]


def ranking():
    rows = []
    for t in tk_default_rows():
        if t.get("status") != "gaps":
            continue
        slug, fam = t["toolkit"], t.get("family")
        firm = [r for r in R["tools"] if r["toolkit"] == slug and r.get("is_default_app") and r["status"] == "hard_gap"
                and r.get("tier") == "user" and not r.get("needs_check")]
        if not firm:
            continue
        # rebuild clause objects from the raw tool data for greedy fix
        tools = {x["slug"]: x for x in scan.load_tools(slug)}
        avail = t["available_scopes"] or t["default_scopes"]
        failing = []
        for r in firm:
            cl = [c for c in scan.clauses(tools[r["tool"]]) if not c["when"]]
            failing.append((r["tool"], scan.evaluate(fam, cl, avail)[0]))
        fix = scan.greedy_fix(fam, failing, avail)
        steps, granted = [], list(avail)
        for s in fix:
            before = sum(1 for _, cl in failing if not scan.evaluate(fam, cl, granted)[0])
            granted.append(s)
            after = sum(1 for _, cl in failing if not scan.evaluate(fam, cl, granted)[0])
            steps.append({"scope": s, "unblocks": after - before,
                          "tools": [tn for tn, cl in failing if not scan.evaluate(fam, cl, granted)[0] and scan.evaluate(fam, cl, granted[:-1])[0]]})
        top1 = steps[0] if steps else None
        rows.append({"toolkit": slug, "name": t["name"], "family": fam, "basis": t["basis"], "tools": t["tools"],
                     "tools_with_scope_info": t["tools_with_scope_info"], "firm_user_gaps": len(firm),
                     "admin_gaps": t["hard_gap_tools"] - t["hard_user_tools"], "needs_check": t["needs_check_tools"],
                     "fix_steps": steps, "top_scope": top1["scope"] if top1 else None, "top_unblocks": top1["unblocks"] if top1 else 0,
                     "firm_tools": [r["tool"] for r in firm]})
    rows.sort(key=lambda r: (-r["firm_user_gaps"], r["toolkit"]))
    return rows


def main():
    rank = ranking()
    d = tk_default_rows()
    tools_total = sum(t.get("tools", 0) for t in d)
    info_total = sum(t.get("tools_with_scope_info", 0) for t in d)
    st = Counter(r["status"] for r in R["tools"] if r.get("is_default_app"))
    firm_total = sum(r["firm_user_gaps"] for r in rank)
    admin_total = sum(t.get("hard_gap_tools", 0) - t.get("hard_user_tools", 0) for t in d if t.get("status") == "gaps")
    chk_total = sum(t.get("needs_check_tools", 0) for t in d)
    vc = Counter(v["result"] for v in VAL)
    decided = vc["confirmed"] + vc["false_positive"]
    precision = round(vc["confirmed"] / decided, 3) if decided else None
    # after the rule fixes: which sampled rows are still firm candidates?
    now = {x["tool"]: x for x in R["tools"] if x.get("is_default_app")}
    still = [v for v in VAL if now[v["tool"]]["status"] == "hard_gap" and not now[v["tool"]].get("needs_check")]
    vc2 = Counter(v["result"] for v in still)
    dec2 = vc2["confirmed"] + vc2["false_positive"]
    post = {"rows_still_flagged": len(still), **vc2, "precision": round(vc2["confirmed"] / dec2, 3) if dec2 else None,
            "dropped_rows": [{"id": v["id"], "toolkit": v["toolkit"], "result": v["result"], "now": "needs_check" if now[v["tool"]].get("needs_check") else now[v["tool"]]["status"]} for v in VAL if v not in still]}
    by_tk = {}
    for v in VAL:
        by_tk.setdefault(v["toolkit"], []).append(v)
    for v in TOPCHK:
        by_tk.setdefault(v["toolkit"], []).append(v)
    summary = {
        "scan_date": "2026-11-29", "managed_toolkits": len(d), "tools_total": tools_total, "tools_with_scope_info": info_total,
        "tool_status_counts": dict(st), "candidate_gaps_all": st["hard_gap"], "candidate_gaps_user_firm": firm_total,
        "candidate_gaps_admin": admin_total, "needs_check": chk_total, "toolkits_with_firm_gaps": len(rank),
        "toolkit_status_counts": dict(Counter(t["status"] for t in d)),
        "validation": {"sample": len(VAL), **vc, "precision_confirmed_over_decided": precision,
                       "toolkits_in_sample": len({v["toolkit"] for v in VAL}), "after_rule_fixes": post},
    }
    json.dump({"summary": summary, "ranking": rank}, open(os.path.join(ROOT, "ranking.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps(summary, indent=1))
    for r in rank[:25]:
        vs = Counter(v["result"] for v in by_tk.get(r["toolkit"], []))
        print(f'{r["toolkit"]:20} firm={r["firm_user_gaps"]:3} admin={r["admin_gaps"]:3} top={r["top_scope"]} +{r["top_unblocks"]} steps={[(s["scope"], s["unblocks"]) for s in r["fix_steps"][:3]]} val={dict(vs)}')


if __name__ == "__main__":
    main()
