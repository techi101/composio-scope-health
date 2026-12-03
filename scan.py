"""Scope health scan for every Composio toolkit with a Composio-managed OAuth app.

Input: the cache written by fetch.py (raw/). No network calls here.

For each toolkit:
  available = composio_managed_auth[app].scopes.available   (what the managed app CAN request)
  default   = auth config default `scopes` + required_scopes (what it requests by default)
For each tool:
  scope_requirements = {all_of: [{any_of: [...]}, ...]}  (falls back to `scopes` as one all_of clause each)
  A clause is met if ANY scope in any_of is granted, directly or through an implication rule (rules.md).
Status per tool and app:
  ok          every clause met by the default request
  soft_gap    met by `available` but not by `default` (customer can add the scope to their auth config)
  hard_gap    some clause can't be met even by `available` (the managed app can't request it; Composio-side fix
              or bring-your-own app needed)
  no_info     tool declares no scopes
Hard gaps found only because an implication rule was NOT applied are marked needs_check.
"""
import csv, glob, json, os, re
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "raw")

# ---------------------------------------------------------------- provider families
MS = {"outlook", "microsoft_teams", "one_drive", "share_point", "excel", "microsoft_365", "microsoft_power_bi",
      "microsoft_powerpoint", "microsoft_todo", "microsoft_word", "microsoft_clarity"}


def family(slug, scopes):
    s = slug.lower()
    if s == "dynamics365":
        return s  # Dataverse resource, not Graph
    if s in MS or s.startswith("microsoft"):
        return "microsoft"
    if s.startswith("google") or s in {"gmail", "youtube"} or any("googleapis.com" in x for x in scopes):
        return "google"
    if s in {"slack", "slackbot"}:
        return "slack"
    if s == "github":
        return "github"
    if s in {"jira", "confluence"}:
        return "atlassian"
    if s.startswith("zoho"):
        return "zoho"
    return s  # provider-specific rules keyed by toolkit slug


def norm(x):
    return x.strip().rstrip(",").strip()


# ---------------------------------------------------------------- implication rules (see rules.md)
GITHUB_PARENT = {  # child -> parents that include it (https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps)
    "repo:status": ["repo"], "repo_deployment": ["repo"], "public_repo": ["repo"], "repo:invite": ["repo"],
    "security_events": ["repo"], "write:org": ["admin:org"], "read:org": ["write:org", "admin:org"],
    "manage_runners:org": ["admin:org"],
    "write:public_key": ["admin:public_key"], "read:public_key": ["write:public_key", "admin:public_key"],
    "write:repo_hook": ["admin:repo_hook"], "read:repo_hook": ["write:repo_hook", "admin:repo_hook"],
    "read:user": ["user"], "user:email": ["user"], "user:follow": ["user"],
    "read:packages": ["write:packages"], "write:packages": [], "delete:packages": [],
    "write:gpg_key": ["admin:gpg_key"], "read:gpg_key": ["write:gpg_key", "admin:gpg_key"],
    "read:project": ["project"], "read:enterprise": ["admin:enterprise"], "manage_billing:enterprise": ["admin:enterprise"],
    "read:audit_log": ["admin:enterprise"], "read:discussion": ["write:discussion"],
}
G = "https://www.googleapis.com/auth/"
GOOGLE_ALIAS = {"email": G + "userinfo.email", "profile": G + "userinfo.profile"}


def g_full(x):
    x = GOOGLE_ALIAS.get(x, x)
    if not x.startswith("http") and x not in ("openid",):
        return G + x
    return x.replace("http://", "https://")


def google_covers(have, need):
    """have, need are full Google scope URLs."""
    if have == need:
        return "exact"
    if need.startswith(G + "gmail.") and have == "https://mail.google.com/":
        return "G2 mail.google.com covers gmail.*"
    if have.startswith(G) and need.startswith(G):
        h, n = have[len(G):], need[len(G):]
        if n == h + ".readonly":
            return "G3 X covers X.readonly"
        # family-wide parents documented by Google as full access to that product
        for base in ("drive", "calendar", "spreadsheets", "documents", "presentations", "youtube", "tasks", "photoslibrary"):
            if h == base and n.startswith(base + ".") and not n.startswith(base + ".other"):
                return f"G4 {base} covers {base}.*"
        if h == "youtube.force-ssl" and n in ("youtube", "youtube.readonly"):
            return "G5 youtube.force-ssl covers youtube"
        if h == "gmail.modify" and n in ("gmail.readonly", "gmail.compose", "gmail.send", "gmail.insert", "gmail.labels", "gmail.metadata"):
            return "G6 gmail.modify covers read/compose/send/labels"
        if h == "gmail.compose" and n == "gmail.send":
            return "G6 gmail.compose covers gmail.send"
        if h.endswith(".readonly") is False and n == h + ".metadata.readonly":
            return "G3 X covers X.metadata.readonly"
        if h == "calendar.events" and n == "calendar.events.readonly":
            return "G3 X covers X.readonly"
        if h == "contacts" and n == "contacts.readonly":
            return "G3 X covers X.readonly"
        if h == "bigquery" and n in ("bigquery.readonly", "cloud-platform.read-only"):
            return "G4 bigquery covers bigquery.readonly"
        if h == "cloud-platform" and n in ("bigquery", "bigquery.readonly", "cloud-platform.read-only", "devstorage.read_only", "devstorage.read_write", "devstorage.full_control"):
            return "G7 cloud-platform covers Cloud APIs"
        if h == "adwords" and n == "adwords":
            return "exact"
        if h == "analytics.edit" and n == "analytics.readonly":
            return "G3 edit covers readonly"
        if h == "analytics" and n == "analytics.readonly":
            return "G3 X covers X.readonly"
        if h == "webmasters" and n == "webmasters.readonly":
            return "G3 X covers X.readonly"
        if h == "classroom.courses" and n == "classroom.courses.readonly":
            return "G3 X covers X.readonly"
        if h.startswith("classroom.") and n == h + ".readonly":
            return "G3 X covers X.readonly"
    return None


MS_RES = re.compile(r"^(?:https://graph\.microsoft\.com/)?([A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*)$")


def ms_parts(x):
    lx = x.lower()
    if lx.startswith("https://graph.microsoft.com/") or lx.startswith("https://analysis.windows.net/powerbi/api/"):
        x = x.split("/")[-1]
    p = x.split(".")
    if len(p) < 2:
        return None
    res, act, rest = p[0].lower(), p[1].lower(), [q.lower() for q in p[2:]]
    return res, act, tuple(rest)


def ms_short(x):
    lx = x.lower()
    for pre in ("https://graph.microsoft.com/", "https://analysis.windows.net/powerbi/api/"):
        if lx.startswith(pre):
            return lx[len(pre):]
    return lx


def ms_covers(have, need):
    if have.lower() == need.lower():
        return "exact"
    if ms_short(have) == ms_short(need):
        return "A same permission with/without resource URL prefix"
    h, n = ms_parts(have), ms_parts(need)
    if not h or not n or h[0] != n[0]:
        return None
    hres, hact, hx = h
    nres, nact, nx = n
    # M1 ReadWrite covers Read (same suffix)
    act_ok = hact == nact or (hact == "readwrite" and nact in ("read", "readbasic")) or (hact == "read" and nact == "readbasic")
    if not act_ok:
        return None
    if hx == nx:
        return "M1 ReadWrite covers Read" if hact != nact else "exact"
    # M2 .All covers the user-only form: X.Read.All covers X.Read
    if hx == ("all",) and nx == ():
        return "M2 X.All covers X"
    return None


def slack_covers(have, need):
    return "exact" if have == need else None  # Slack documents no hierarchy (provider_rules/slack.md)


def github_covers(have, need):
    if have == need:
        return "exact"
    if have in GITHUB_PARENT.get(need, []):
        return "H1 GitHub parent scope"
    # transitive (read:org <- write:org <- admin:org) already listed
    return None


# Documented parent -> children for long-tail providers (sources in rules.md, section D)
PARENTS = {
    "bitbucket": {"repository:write": ["repository"], "pullrequest": ["repository"], "pullrequest:write": ["pullrequest", "repository", "repository:write"],
                  "project": ["repository"], "issue:write": ["issue"], "snippet:write": ["snippet"], "wiki": [], "account:write": ["account"],
                  "runner:write": ["runner"]},
    "stripe": {"read_write": ["read_only"]},
    "contentful": {"content_management_manage": ["content_management_read"]},
    "metaads": {"ads_management": ["ads_read"]},
    "calendly": {},  # write->read handled below (documented by Calendly)
    "salesforce": {"full": ["api", "chatter_api", "visualforce", "web", "content", "wave_api", "custom_permissions", "cdp_query_api"], "api": ["chatter_api"], "web": ["visualforce"]},
    "supabase": {},
    "todoist": {"data:read_write": ["data:read", "task:add"]},  # Todoist: data:read_write "includes task:add and data:read"
}


def other_covers(have, need, slug=None):
    h, n = have.lower(), need.lower()
    if h == n:
        return "exact"
    if slug in PARENTS and n in [x.lower() for x in PARENTS[slug].get(have, PARENTS[slug].get(h, []))]:
        return f"D {slug}: {have} includes {need}"
    if slug == "supabase" and h == "all":
        return "D supabase: legacy 'all' covers every scope"
    if slug == "calendly" and h.endswith(":write") and n == h[:-6] + ":read":
        return "D calendly: write includes read"
    if slug == "webex" and h == "spark:all" and n.startswith("spark:"):
        return "D webex: spark:all = full access to the user's Webex account (spark:* scopes)"
    if slug == "crowdin" and n == h + ".read":
        return "D crowdin: bare scope includes .read"
    if slug == "dynamics365" and n == "user_impersonation" and h.endswith("/user_impersonation"):
        return "A dynamics365: resource-qualified user_impersonation"
    return None


def zoho_covers(have, need):
    h, n = have.lower(), need.lower()
    if h == n:
        return "exact"
    # Zoho: <Service>.fullaccess.all = whole service; <prefix>.ALL = every operation under prefix
    hs = h.split(".")
    if len(hs) >= 3 and hs[1] == "fullaccess" and hs[2] == "all" and n.split(".")[0] == hs[0]:
        return "Z1 Zoho fullaccess.all covers the service"
    if h.endswith(".all"):
        pre = h[:-4]
        if n.startswith(pre + "."):
            return "Z2 Zoho <prefix>.ALL covers <prefix>.*"
    return None


COVER = {"microsoft": ms_covers, "google": google_covers, "slack": slack_covers, "github": github_covers, "zoho": zoho_covers}
UMBRELLA = re.compile(r"(/\.default$|^\.default$)", re.I)


def split_need(need):
    """'read write' (Capsule) = two scopes both needed. Display names like 'Read conversations' are not split."""
    parts = need.split()
    if len(parts) > 1 and all(re.fullmatch(r"[a-z0-9_:.\-]+", p) for p in parts):
        return parts
    return [need]


ADMIN = re.compile(r"(^admin|[:._]admin\b|:admin$|admin:|tenant\.|^members\.|^groups\.|^team_|\.team_|manage_enterprise|enterprise|directory\.|:master$|org:admin|harvest:users:|auditlog|^policy\.|rolemanagement|sites\.fullcontrol|admin\.directory|calendar/resource)", re.I)


def tier(missing_clauses):
    """'admin' if every way to meet every missing clause needs an admin/tenant/enterprise-level scope."""
    def alt_admin(a):
        return any(ADMIN.search(x.split("/")[-1]) or ADMIN.search(x) for x in a)
    return "admin" if all(all(alt_admin(a) for a in c["alts"]) for c in missing_clauses) else "user"


def heuristic_cover(fam, granted, need):
    """Plausible but NOT applied rules (rules.md section H). A gap they would close is marked needs_check."""
    n = need.lower()
    for g in granted:
        h = g.lower()
        if len(need.split()) > 1:
            return "H8 space-joined value is one of several accepted scope strings (Capsule), not a list of required scopes"
        if fam == "slack" and n in ("channels:write", "groups:write", "im:write", "mpim:write") and h in ("channels:join", "channels:manage"):
            return "H9 Slack: tool metadata lists the user-token scope; bot tokens use channels:join/manage"
        if fam == "figma" and n == "files:read" and h.startswith("file_"):
            return "H figma: files:read is deprecated, replaced by granular file_* scopes"
        if fam == "prisma" and h == "workspace:admin":
            return "H prisma: workspace:admin may be the umbrella scope"
        if UMBRELLA.search(h):
            return "H .default = whatever the app registration has (console-defined)"
        if n.startswith(h + ".") or n.startswith(h + ":"):
            return "H bare/area scope may cover its sub-scopes"
        for w, r in ((":write", ":read"), (".write", ".read"), (":read-write", ":read"), (".readwrite", ".read"),
                     (":full", ":read"), ("_write", "_read"), (".all", ".read"), (".manage", ".read")):
            if h.endswith(w) and n == h[: -len(w)] + r:
                return "H write-covers-read"
        if fam == "google":
            if h.rstrip("/") == "https://mail.google.com" and "gmail." in n:
                return "H mail.google.com covers gmail.*"
            hb = h.split("/")[-1]; nb = n.split("/")[-1]
            if nb.startswith(hb + "."):
                return "H google base covers base.*"
        if fam == "microsoft":
            hp, np_ = ms_parts(g), ms_parts(need)
            if hp and np_ and hp[0] in ("directory", "group", "sites") and np_[0] in ("user", "group", "groupmember", "tasks", "files") and                     (hp[1] == np_[1] or hp[1] == "readwrite"):
                return "H Directory/Group/Sites cover User/Group/Tasks/Files on some endpoints"
        if fam == "atlassian" and h.replace("write:", "read:") == n:
            return "H write covers read"
    return None


def covered(fam, granted, need):
    """Return the rule name that makes `need` granted, or None."""
    parts = split_need(need)
    if len(parts) > 1:
        rs = [covered(fam, granted, p) for p in parts]
        return "S split space-joined scopes" if all(rs) else None
    if fam == "google":
        need = g_full(need)
        granted = [g_full(g) for g in granted]
    for g in granted:
        r = COVER[fam](g, need) if fam in COVER else other_covers(g, need, fam)
        if r:
            return r
    return None


# ---------------------------------------------------------------- loaders
def split_scopes(s):
    if not s:
        return []
    if isinstance(s, list):
        return [norm(x) for x in s if norm(x)]
    return [norm(x) for x in re.split(r"[,\s]+", s) if norm(x)]


def load_toolkit(slug):
    return json.load(open(os.path.join(RAW, "toolkits", f"{slug}.json"), encoding="utf-8"))


def load_tools(slug):
    out = []
    for f in sorted(glob.glob(os.path.join(RAW, "tools", f"{slug}_p*.json")), key=lambda p: int(re.search(r"_p(\d+)\.json$", p).group(1))):
        out += json.load(open(f, encoding="utf-8")).get("items", [])
    seen, uniq = set(), []
    for t in out:
        if t["slug"] in seen:
            continue
        seen.add(t["slug"]); uniq.append(t)
    return uniq


def managed_apps(tk):
    modes = set(tk.get("composio_managed_auth_schemes") or [])
    apps = [a for a in (tk.get("composio_managed_auth") or []) if a.get("mode") in modes or not modes]
    return apps


def default_request(tk, mode):
    out = []
    for a in tk.get("auth_config_details") or []:
        if a.get("mode") != mode:
            continue
        out += a.get("required_scopes") or []
        f = (a.get("fields") or {}).get("auth_config_creation") or {}
        for x in (f.get("required") or []) + (f.get("optional") or []):
            if x.get("name") in ("scopes", "user_scopes") and x.get("default"):
                out += split_scopes(x["default"])
    return sorted(set(out))


def dnf(node):
    """Requirement node -> list of alternatives; each alternative is a list of scopes that are all needed."""
    if isinstance(node, str):
        return [[node]]
    if isinstance(node, list):
        node = {"all_of": node}
    if "any_of" in node:
        out = []
        for x in node["any_of"]:
            out += dnf(x)
        return out
    if "all_of" in node:
        alts = [[]]
        for x in node["all_of"]:
            alts = [a + b for a in alts for b in dnf(x)]
        return alts
    return []


def clauses(tool):
    """List of clauses; each clause = {"alts": [[scope, ...], ...], "when": condition or None}.
    A clause is met when every scope of at least one alternative is granted."""
    r = tool.get("scope_requirements") or {}
    cl = []
    for c in r.get("all_of") or []:
        if isinstance(c, str):          # plain string = one required scope (seen in Facebook tools)
            cl.append({"alts": [[c]], "when": None})
        elif isinstance(c, dict) and (c.get("any_of") or c.get("all_of")):
            node = {k: v for k, v in c.items() if k in ("any_of", "all_of")}
            alts = [sorted(set(a)) for a in dnf(node)]
            cl.append({"alts": alts, "when": c.get("when")})
    if not cl and tool.get("scopes"):
        # Flat list only (no scope_requirements). Validation showed these lists are sometimes alternatives
        # (Power BI "Read.All or ReadWrite.All") and sometimes all needed. One any_of clause; main() marks
        # "some but not all granted" as needs_check (partial) instead of a firm gap.
        sc = list(dict.fromkeys(tool["scopes"]))
        cl = [{"alts": [[x] for x in sc], "when": None, "flat_all": sc if len(sc) > 1 else None}]
    return cl


def show(c):
    return " | ".join(" + ".join(a) for a in c["alts"]) + (f"  [only when {json.dumps(c['when'])}]" if c.get("when") else "")


def evaluate(fam, cl, granted):
    """Return (unmet clauses, rules used)."""
    unmet, rules = [], []
    for c in cl:
        hit = None
        for alt in c["alts"]:
            rs = [covered(fam, granted, s) for s in alt]
            if all(rs):
                hit = rs
                break
        if hit:
            rules += hit
        else:
            unmet.append(c)
    return unmet, rules


def near_miss(fam, granted, clause):
    """A rule we chose NOT to apply might cover it (rules.md, 'heuristic' rules) -> needs check."""
    for alt in clause["alts"]:
        if all(heuristic_cover(fam, granted, s) or covered(fam, granted, s) for s in alt):
            return True
    return False


def greedy_fix(fam, failing, granted):
    """Small set of scopes that meets all failing clauses: pick the scope that completes the most tools,
    tie-broken by how many unmet clauses mention it."""
    chosen = []
    remaining = [(t, cl) for t, cl in failing if cl]
    while remaining and len(chosen) < 25:
        g0 = list(granted) + chosen
        unmet = [(t, evaluate(fam, cl, g0)[0]) for t, cl in remaining]
        freq = Counter(x for _, um in unmet for c in um for a in c["alts"] for x in a)
        best, best_key = None, None
        for s, f in freq.most_common(40):
            full = sum(1 for _, um in unmet if not evaluate(fam, um, g0 + [s])[0])
            key = (full, f, -len(s))
            if best_key is None or key > best_key:
                best, best_key = s, key
        if best is None:
            break
        chosen.append(best)
        remaining = [(t, cl) for t, cl in remaining if evaluate(fam, cl, list(granted) + chosen)[0]]
    return chosen


def main():
    cat = json.load(open(os.path.join(RAW, "toolkits_docs.json"), encoding="utf-8"))
    managed = sorted([t for t in cat if t.get("composioManagedAuthSchemes")], key=lambda t: t["slug"])
    tool_rows, tk_rows = [], []
    for t in managed:
        slug = t["slug"]
        tk = load_toolkit(slug)
        tools = load_tools(slug)
        apps = managed_apps(tk)
        if not apps:
            tk_rows.append({"toolkit": slug, "name": t["name"], "status": "no_managed_app_in_api", "tools": len(tools)}); continue
        for app in apps:
            mode = app.get("mode")
            avail_api = sorted(set((app.get("scopes") or {}).get("available") or []))
            default = default_request(tk, mode)
            # basis: the managed app's own list; if the API publishes none, fall back to the auth config default
            basis = "managed_available" if avail_api else ("auth_config_default" if default else "none")
            avail = avail_api or default
            fam = family(slug, avail + default)
            n_info = 0
            hard, soft = [], []
            rule_use = Counter()
            for tool in tools:
                if tool.get("is_deprecated") or (tool.get("deprecated") or {}).get("is_deprecated"):
                    continue
                cl_all = clauses(tool)
                cl = [c for c in cl_all if not c["when"]]
                cond = [c for c in cl_all if c["when"]]
                row = {"toolkit": slug, "managed_app_id": app.get("managed_app_id"), "is_default_app": bool(app.get("is_default")),
                       "family": fam, "tool": tool["slug"], "tool_name": tool.get("name"),
                       "requirements": [show(c) for c in cl_all]}
                if not cl_all:
                    row["status"] = "no_info"; tool_rows.append(row); continue
                n_info += 1
                un_a, rules_a = evaluate(fam, cl, avail)
                un_d, _ = evaluate(fam, cl, default) if default else (un_a, [])
                rule_use.update(r for r in rules_a if r != "exact")
                partial = []
                for c in cl:
                    if c.get("flat_all") and c not in un_a:
                        miss = [x for x in c["flat_all"] if not covered(fam, avail, x)]
                        if miss:
                            partial.append(miss)
                un_c, _ = evaluate(fam, cond, avail)
                if un_c:
                    row["conditional_missing"] = [show(c) for c in un_c]
                if un_a and basis == "none":
                    row["status"] = "unknown_scope_list"
                elif un_a and (slug == "intercom" or all(re.search(r"[A-Z].* ", x) for c in un_a for a in c["alts"] for x in a)):
                    row["status"] = "incomparable"   # tool lists permission display names, not scope ids (Intercom)
                elif un_a:
                    row["status"] = "hard_gap"
                    row["missing"] = [show(c) for c in un_a]
                    row["needs_check"] = any(near_miss(fam, avail, c) for c in un_a)
                    row["tier"] = tier(un_a)
                    hard.append((tool["slug"], un_a))
                elif un_d and default:
                    row["status"] = "soft_gap"; row["missing"] = [show(c) for c in un_d]
                    soft.append((tool["slug"], un_d))
                elif partial:
                    row["status"] = "hard_gap"; row["needs_check"] = True; row["tier"] = "user"
                    row["missing"] = [" + ".join(m) + "  [flat scope list: some listed scopes are granted; the rest may be alternatives]" for m in partial]
                    hard.append((tool["slug"], []))
                else:
                    row["status"] = "ok"
                row["rules_used"] = sorted(set(r for r in rules_a if r != "exact"))
                tool_rows.append(row)
            fix = greedy_fix(fam, hard, avail) if hard else []
            nc = sum(1 for r in tool_rows if r["toolkit"] == slug and r["managed_app_id"] == app.get("managed_app_id") and r.get("needs_check"))
            # tools unblocked by each fix scope alone
            per_scope = []
            for s in fix:
                n = sum(1 for _, cl in hard if not evaluate(fam, cl, avail + [s])[0])
                per_scope.append({"scope": s, "unblocks_alone": n})
            unblock_all = sum(1 for _, cl in hard if not evaluate(fam, cl, avail + fix)[0])
            missing_counter = Counter(show(c) for _, cl in hard for c in cl)
            tk_rows.append({
                "toolkit": slug, "name": t["name"], "family": fam, "managed_app_id": app.get("managed_app_id"),
                "is_default_app": bool(app.get("is_default")), "tools": len(tools), "tools_with_scope_info": n_info,
                "available_scopes": avail_api, "default_scopes": default, "basis": basis,
                "unknown_tools": sum(1 for r in tool_rows if r["toolkit"] == slug and r["managed_app_id"] == app.get("managed_app_id") and r["status"] in ("unknown_scope_list", "incomparable")),
                "hard_gap_tools": len(hard), "soft_gap_tools": len(soft),
                "hard_gap_list": [s for s, _ in hard], "soft_gap_list": [s for s, _ in soft],
                "top_missing": [{"needs": k, "tools": v} for k, v in missing_counter.most_common(8)],
                "needs_check_tools": nc,
                "hard_user_tools": sum(1 for r in tool_rows if r["toolkit"] == slug and r["managed_app_id"] == app.get("managed_app_id") and r["status"] == "hard_gap" and r.get("tier") == "user"),
                "hard_user_firm_tools": sum(1 for r in tool_rows if r["toolkit"] == slug and r["managed_app_id"] == app.get("managed_app_id") and r["status"] == "hard_gap" and r.get("tier") == "user" and not r.get("needs_check")), "conditional_gap_tools": sum(1 for r in tool_rows if r["toolkit"] == slug and r["managed_app_id"] == app.get("managed_app_id") and r.get("conditional_missing")),
                "fix_scopes": per_scope, "fix_unblocks": unblock_all, "rules_used": dict(rule_use),
                "status": "incomparable" if slug == "intercom" else "no_scope_info" if n_info == 0 else ("no_scope_list" if basis == "none" else ("gaps" if hard else "clean")),
            })
    json.dump({"toolkits": tk_rows, "tools": tool_rows}, open(os.path.join(ROOT, "results.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    with open(os.path.join(ROOT, "results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["toolkit", "managed_app_id", "is_default_app", "tool", "status", "tier", "needs_check", "missing_any_of_groups", "requirements"])
        for r in tool_rows:
            if r["status"] in ("hard_gap", "soft_gap"):
                w.writerow([r["toolkit"], r["managed_app_id"], r["is_default_app"], r["tool"], r["status"], r.get("tier", ""), r.get("needs_check", ""),
                            " AND ".join("(" + c + ")" for c in r.get("missing", [])),
                            " AND ".join("(" + c + ")" for c in r["requirements"])])
    # summary print
    st = Counter(r["status"] for r in tk_rows)
    d = [r for r in tk_rows if r.get("is_default_app", True)]
    print("toolkits", len(managed), "app rows", len(tk_rows), dict(st))
    print("tools total", sum(r.get("tools", 0) for r in d), "with info", sum(r.get("tools_with_scope_info", 0) for r in d))
    print("hard gaps (default apps)", sum(r.get("hard_gap_tools", 0) for r in d), "soft", sum(r.get("soft_gap_tools", 0) for r in d))
    print("user-tier firm (default apps)", sum(r.get("hard_user_firm_tools", 0) for r in d), "admin-tier", sum(r.get("hard_gap_tools", 0) - r.get("hard_user_tools", 0) for r in d))
    print("needs_check (default apps)", sum(r.get("needs_check_tools", 0) for r in d))
    for r in sorted(tk_rows, key=lambda r: -r.get("hard_user_firm_tools", 0))[:45]:
        if r.get("hard_gap_tools"):
            print(f'{r["toolkit"]:20} def={r["is_default_app"]!s:5} basis={r["basis"][:7]} info={r["tools_with_scope_info"]:4}/{r["tools"]:4} hard={r["hard_gap_tools"]:3} user={r["hard_user_tools"]:3} firm={r["hard_user_firm_tools"]:3} chk={r["needs_check_tools"]:3} unk={r["unknown_tools"]:3} fix={[(x["scope"], x["unblocks_alone"]) for x in r["fix_scopes"][:3]]}')


if __name__ == "__main__":
    main()
