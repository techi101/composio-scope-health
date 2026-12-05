"""Write site/inspector.json: per gap toolkit, the managed app's scopes and the tools that need one it lacks."""
import json, collections
r = json.load(open("results.json", encoding="utf-8"))
d = json.load(open("site/data.json", encoding="utf-8"))
tk = {x["toolkit"]: x for x in r["toolkits"]}
firm = [t for t in r["tools"] if t["status"] == "hard_gap" and t.get("tier") == "user" and not t.get("needs_check")]
print("firm user gaps:", len(firm))
by = collections.defaultdict(list)
for t in firm: by[t["toolkit"]].append(t)
# Live runs through Composio Connect's managed connection (validation/live_run_todo_5dec.json).
LIVE = {
    "outlook": {
        "date": "5 Dec 2026",
        "failed": {"tool": "OUTLOOK_LIST_TO_DO_LISTS", "name": "List To Do lists", "status": 401,
                   "url": "GET https://graph.microsoft.com/v1.0/me/todo/lists",
                   "request_id": "6c995530-69d8-4e64-9e35-099c23bdeba6"},
        "control": {"tool": "OUTLOOK_LIST_MESSAGES", "name": "List messages", "status": 200},
        "log_id": "log_HCDeCqOTKLZU",
        "provider": "Microsoft Graph", "said": "",
        "conclusion": "so the account and token work. Graph's 401 body (UnknownError, empty message) does not name a scope, so this is consistent with the missing Tasks scope rather than proof of it; the Zoom run below names its missing scope explicitly. Tested on a personal Microsoft account.",
    },
    "zoom": {
        "date": "5 Dec 2026",
        "failed": {"tool": "ZOOM_CREATE_WHITEBOARD", "name": "Create whiteboard", "status": 401,
                   "url": "POST https://api.zoom.us/v2/whiteboards", "request_id": ""},
        "control": {"tool": "ZOOM_LIST_MEETINGS", "name": "List meetings", "status": 200},
        "log_id": "log_x3m1ER3QVuCs",
        "provider": "Zoom",
        "said": "Invalid access token, does not contain scopes:[whiteboard:write:whiteboard,whiteboard:write:whiteboard:admin]",
        "conclusion": "so the account and token work; Zoom names the missing whiteboard scope itself, which is the scope this scan flagged.",
        "extra": "Add whiteboard collaborator also fails on a missing scope (Zoom's message lists whiteboard:write:collaborator:admin; the scan flagged whiteboard:write:collaborator or its :admin variant), but Composio reports it as successful: true with Zoom's error in the body, so an agent believes the collaborator was added.",
    },
}
out = []
for g in d["gaps"]:
    s = g["toolkit_slug"]; k = tk[s]
    scopes = k["available_scopes"] or k["default_scopes"]
    tools = sorted(by[s], key=lambda t: (t["missing"][0] if t["missing"] else "", t["tool"]))
    out.append({
        "slug": s, "name": g["toolkit"], "status": g["status"],
        "basis": k["basis"], "granted": scopes,
        "tools_total": k["tools"], "gap_count": len(tools),
        "fixes": k["fix_scopes"][:5],
        "gaps": [{"tool": t["tool"], "name": t["tool_name"], "missing": t["missing"]} for t in tools],
        "doc": g["provider_doc_url"], "toolkit_url": g.get("toolkit_url"),
        "note": (g.get("rereview_risk") or {}).get("note", ""),
        "live": LIVE.get(s),
    })
    print(s, len(tools), g["tools_affected"])
json.dump(out, open("site/inspector.json", "w", encoding="utf-8"), ensure_ascii=False)
