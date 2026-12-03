# Findings: scope health of Composio's managed-OAuth toolkits

Scan date 29 Nov 2026. Independent work by Nitesh Kumar Yadav; not affiliated with Composio.
Inputs: Composio's public toolkit catalog plus read-only API calls (`GET /api/v3/toolkits/{slug}`,
`GET /api/v3/tools?toolkit_slug=...&toolkit_versions=latest`). Code: `fetch.py`, `scan.py`, `report.py`,
`build_site.py`. Rules: `rules.md`. Validation: `VALIDATION.md`.

## The question

For each of the 133 toolkits where Composio supplies the OAuth app: does every tool ask for scopes that the
managed app can request? If a tool needs a scope the managed app never asks for, every user who connects
through the managed app gets a token without it, and the call fails (401/403). This is the 2 Nov Outlook check
(To Do tools need `Tasks.ReadWrite`) generalised to every managed toolkit.

What is compared: the tool's `scope_requirements` (Composio's own metadata) against the managed app's
`composio_managed_auth[].scopes.available`, the list Composio's docs describe as the scopes the managed app
"can request". This is not a live consent screen (see Limits).

## Headline numbers

| | |
|---|---|
| Toolkits with a managed OAuth app | 133 (127 in the 3 Nov 2026 snapshot) |
| Tools in those toolkits | 16,421 |
| Tools that declare scopes | 12,176 (4,245 declare none) |
| Tools fine | 8,974 |
| **Candidate gaps (user-level, firm)** | **1,439 tools in 58 toolkits** |
| Admin/enterprise-only gaps (counted apart) | 302 (GitHub org admin 91, Dropbox team 57, Power BI tenant 56, Slack admin 40, ...) |
| Needs check (a plausible but undocumented rule would close it) | 600 |
| Random validation sample | 36 rows, 24 toolkits: 25 confirmed, 10 false positive, 1 inconclusive |
| First-pass precision | **71%** (25 / 35 decided) |
| After fixing the rules behind the false positives | 24 / 28 still-flagged sampled rows confirmed (86%; optimistic, same sample) |

## Top findings (confirmed against the provider's docs)

| # | Toolkit | Scope to add | Tools it unblocks | Evidence | Re-review cost |
|---|---|---|---|---|---|
| 1 | Microsoft 365 | `Sites.ReadWrite.All` | 87 SharePoint list/page/permission tools | Sample row 13 (list item version: Sites.Read.All or Sites.ReadWrite.All) and row 10 confirmed; row 8 (getAllSites) was a false positive because that endpoint is app-only | Delegated admin consent = **No** (users can consent). Next: `Group.ReadWrite.All` +77 (admin consent Yes), `Chat.ReadWrite` +23 (No). Managed list not published; compared with the auth config default |
| 2 | HubSpot | `automation` | 13 workflow tools; 116 tools in total lack conversations, marketing, automation and email-object scopes | Sample rows 4, 23, 25 all confirmed from HubSpot's spec (`conversations.read`, `crm.schemas.custom.write`, `marketing.campaigns.write`) | No review step found in HubSpot docs; some endpoints are Enterprise / Marketing Pro only |
| 3 | Outlook | `Tasks.ReadWrite` | 10 tools: 7 Microsoft To Do + 3 Planner | Graph `todotasklist-list-tasks`: delegated Tasks.Read / Tasks.ReadWrite; sample row 31 (group threads) also confirmed | Delegated admin consent = **No**. Same result as the 2 Nov Outlook check (5 To Do tools then, 7 now) |
| 4 | Hugging Face | `manage-repos` / `write-repos` | 29 create/commit/branch tools; 91 in total | The managed app lists only `openid profile email`; HF's OAuth doc lists `read-repos`, `write-repos`, `manage-repos`, `webhooks`. Row 34 (webhooks) confirmed | None found. Caveat: the 40 read tools work on **public** repos without a scope |
| 5 | Attio | `record_permission:read-write` | 26 record create/update/delete tools | Managed app has `record_permission:read` only; row 28 (`list_entry:read-write`) confirmed from Attio's endpoint page | Attio sets scopes in its app console; confirm by token introspection |
| 6 | Power BI | `Dataset.ReadWrite.All` | 57 tools | Row 1 (`Workspace.ReadWrite.All` for Delete Group) confirmed; rows 24 and 33 were false positives | Managed list not published; compared with the auth config default |

More candidates with confirmed sample rows: Greenhouse (97 tools; 3/3 sampled confirmed; Harvest v3 scopes not in the
managed list), GitHub (86 user-level, mostly `read:org`/`write:org`; row 36 confirmed, row 14 inconclusive),
Zoom (63; 2/2), Google Classroom (41; `classroom.addons.teacher` +21), Crowdin (77), Productboard (`entities:read` +8),
Reddit (`privatemessages` +5), Dub (`domains.write`), Gong (`api:coaching:read`), Yandex (`metrika:read`),
Zoho CRM (`ZohoCRM.org.READ`), Meta Ads (lead forms need `pages_*`). Full ranked list: `ranking.json` and the page.

## Patterns worth knowing (from the false positives)

1. **Doc alternatives stored as "all required".** When a tool has only a flat `scopes` list, Power BI stores the doc's
   "Report.Read.All **or** Report.ReadWrite.All" as two required scopes. Scanner fix: a flat list counts as
   "any of", and "some granted, rest missing" is only needs-check.
2. **Umbrella scopes.** Todoist `data:read_write` includes `data:read`; Prisma has one scope (`workspace:admin`);
   Webex `spark:all`. Now applied or marked needs-check.
3. **Bot vs user token.** Slackbot's metadata lists `channels:write` (a user-token scope); bots use `channels:join`.
4. **Metadata errors no rule can catch** (4 of 36): a scope that doesn't exist (`inference-endpoints.manage`; the real one,
   `write-endpoints`, is also missing), an endpoint that needs no auth (Roam SCIM schema), and app-only endpoints inside a
   user-token toolkit (Graph `getAllSites`, Discord command permissions). These are worth fixing on the metadata side:
   the tool is either broken for every user, or its metadata misleads anyone debugging a 403.

## Supply and catalog health (public data)

* Managed OAuth toolkits: 127 on 3 Nov, 133 on 29 Nov. Added: Meta Ads, Microsoft 365, Power BI, PowerPoint,
  Microsoft To Do, Word, Resend. Removed: Strava. 182 user-OAuth toolkits are still bring-your-own.
* **None of the 7 newly managed toolkits publishes `scopes.available` for its managed app** in the API (13 toolkits
  in total lack it). For those, a developer can't check scopes before connecting; the scan fell back to the auth config default.
* 9 managed toolkits publish no scope list at all (Asana, Box, Calendly, Cal, FreeAgent, Monday, Notion, Timely, YNAB).
  Several of these set scopes in the provider's console, so they are reported as unknown, not as gaps.
* 19 managed toolkits have no scope metadata on any tool (e.g. Twitch 131 tools, Basecamp, ClickUp, Mailchimp,
  PowerPoint, Word, Google Ads).

## Checked and fine (35 toolkits, zero gaps)

Every tool's declared scopes fit inside the managed app's list:
Salesforce (555 tools), PagerDuty (353), Zoho Books (322), GitLab (270), Supabase (187), Wrike (135), Excel (124),
Google Drive (92), OneNote (88), Miro (83), Shippo (83), Reddit Ads (83), Google Sheets (50), Aircall (48),
Google Docs (46), Zoho Mail (46), Linear (42), Canva (42), Mural (40), Typeform (36), Instagram (33), Trello (29),
Kit (28), Microsoft To Do (25), Google Meet (25), Airtable (24), Gorgias (19), Google Tasks (16), TickTick (12),
Gumroad (11), Fathom (10), Google Slides (7), Dart (4), Linkhut (1).
Gmail and Google Calendar have only 1 and 2 candidates (a contacts tool, and Workspace-admin resource calendars).
Intercom is excluded: its tools name permissions in a different vocabulary from the managed list.

## Limits (plain)

* Static check. No connection was made and no tool was run. The read-only key can't create sessions, so the
  live consent screen was not seen. If the managed app is registered with more scopes than the API lists, some gaps are not real.
* The toolkit-level "confirmed" label means at least one sampled tool in that toolkit was checked against the
  provider's doc. The other tools in each count are candidates.
* Precision (71%) is measured on 36 rows. The 86% after-fix figure uses the same rows that taught the fixes, so it is optimistic.
* Tool metadata can be wrong: about 1 in 9 sampled rows were metadata errors.
* Public data: read tools on public resources (Hugging Face, GitHub) may work without the scope.
* Adding scopes has costs: Microsoft `*.All` scopes often need tenant admin consent; Google sensitive/restricted
  scopes need re-verification (restricted ones a CASA security assessment); Meta and LinkedIn need app review.
