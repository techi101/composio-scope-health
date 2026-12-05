# Scope Health: Composio managed OAuth scope audit

![Scope Health: Outlook's managed app consent screen next to the 10 tools it breaks](docs/screenshot.png)

**Live:** https://composio-scope-health.cf-hub.workers.dev

**The problem.** A Composio toolkit can use a Composio-managed OAuth app, so users connect without registering their own app. A tool on that toolkit only works if the managed app requests the scope the tool needs. If the scope isn't requested, the user's token doesn't have it and the provider refuses the call (401 or 403).

**The result.** I compared every tool's declared scopes against the scopes its managed app can request, across all 133 managed toolkits (16,421 tools, scan of 29 Nov 2026). **1,439 tools in 58 toolkits need a normal user scope the managed app doesn't list.** Examples:

| Toolkit | Add this scope | Tools it unblocks |
|---|---|---|
| Microsoft 365 | `Sites.ReadWrite.All` | 87 (SharePoint), user can consent |
| Attio | `record_permission:read-write` | 26 |
| HubSpot | `automation` | 13 |
| Outlook | `Tasks.ReadWrite` | 10 (To Do and Planner), user can consent |

**How sure.** I hand-checked 36 random rows against provider API docs: 25 confirmed, 10 false positives, 1 inconclusive. That's 71% of the 35 rows that could be decided. After fixing the rules behind the false positives it's 86%, but that number is optimistic because the same rows taught the fixes. See `VALIDATION.md`.

**Live proof (5 Dec 2026).** Through Composio Connect's managed Outlook connection on a personal Microsoft account: `OUTLOOK_LIST_TO_DO_LISTS` returned **401 Unauthorized** from `GET https://graph.microsoft.com/v1.0/me/todo/lists` (Graph request id `6c995530-69d8-4e64-9e35-099c23bdeba6`), while `OUTLOOK_LIST_MESSAGES` on the same connection returned 200. The token works. Graph's 401 body (`UnknownError`, empty message) does not name a scope, so this is consistent with the missing Tasks scope rather than proof of it; the Zoom run below names its scope explicitly. Raw response: `validation/live_run_todo_5dec.json`.

**Live proof, Zoom (5 Dec 2026).** Through Composio Connect's managed Zoom connection: `ZOOM_CREATE_WHITEBOARD` returned **401** with Zoom's own message "Invalid access token, does not contain scopes:[whiteboard:write:whiteboard,...]", the exact scope the scan flagged; `ZOOM_LIST_MEETINGS` on the same connection returned 200. `ZOOM_ADD_WHITEBOARD_COLLABORATOR` also failed on a missing scope (Zoom's message lists `whiteboard:write:collaborator:admin`; the scan flagged `whiteboard:write:collaborator` or its `:admin` variant), but Composio reported it as `successful: true` with Zoom's error in the body, a silent failure an agent would trust. Raw responses: `validation/live_run_zoom_*_5dec.json`.

**Limits.** This is a static check using public metadata; only the Outlook To Do and Zoom whiteboard gaps have been run live so far. If a managed app is registered with more scopes than Composio publishes, some gaps aren't real. See `FINDINGS.md` and the "How sure is this" section on the live page.

## How it works

1. `fetch.py` downloads the public toolkit catalogue, then for each managed toolkit reads its managed app's scope list and every tool's declared scope needs from the Composio API (read-only key in `COMPOSIO_API_KEY`).
2. `scan.py` compares them tool by tool. It only applies scope-implication rules that the provider documents, for example Microsoft's ReadWrite covers Read (`provider_rules/`, `rules.md`).
3. `report.py` writes `ranking.json`, `results.json` and `results.csv`. `sample.py` and `write_validation.py` produce the hand-check sample.
4. `build_site.py` and `build_inspector.py` write `site/data.json` and `site/inspector.json`. `site/index.html` is a static page (plain HTML, CSS and JS, no build step) deployed with `npx wrangler deploy`.

Raw downloads (about 220 MB) are not committed. Rerun `fetch.py` to regenerate them.

Independent work by Nitesh Kumar Yadav. Not affiliated with or endorsed by Composio. App logos are served by Composio's public logo service.
