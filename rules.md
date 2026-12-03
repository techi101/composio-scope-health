# Scope rules used by scan.py

Scan date: 29 Nov 2026. Code: `scan.py` (functions `covered`, `heuristic_cover`, `tier`).
Provider research behind each rule: `provider_rules/*.md` (official doc links in each file).

## 0. What is compared

| Side | Where it comes from |
|---|---|
| **What the managed app can ask for** | `GET /api/v3/toolkits/{slug}` → `composio_managed_auth[].scopes.available` for each managed app (`is_default` marks the default one). Composio's docs describe this field as the scopes the managed app "can request" and say "Managed apps can request only the scopes their app supports." |
| Fallback when that list is empty (13 toolkits) | The auth config default `scopes` (+ `required_scopes`) from the same response. Marked `basis = auth_config_default`. This is a form pre-fill, so these rows are weaker evidence. |
| **What a tool needs** | `GET /api/v3/tools?toolkit_slug={slug}&toolkit_versions=latest` → each tool's `scope_requirements`. |

`scope_requirements` is a boolean tree: `{"all_of": [ {"any_of": [...]} , ...]}`. Items can be plain
strings or nested `all_of` groups (HubSpot, Jira, Zoho, Power BI). scan.py flattens each clause into
"alternatives", each one a set of scopes that must all be granted. A clause is met when one alternative is
fully granted. Clauses with a `when` key only apply for some inputs; they are reported separately
(`conditional_missing`), never as a gap.

If a tool has no `scope_requirements`, its flat `scopes` list is treated as **any one of** (validation showed Power BI stores the doc's "Read.All or ReadWrite.All" alternatives this way). It is a firm gap only when none of the listed scopes is granted; if some are granted and some are not, the row is `needs_check`.
If a tool has neither, it is `no_info` and is not judged.

## 1. Statuses

| Status | Meaning |
|---|---|
| `ok` | every clause is met by the managed app's list |
| `hard_gap` (= **candidate gap**) | at least one clause cannot be met by any scope the managed app lists |
| `soft_gap` | met by `available`, but not by the auth config default request |
| `unknown_scope_list` | the API publishes no scope list for the managed app (Box, Asana, Monday, FreeAgent, ...) |
| `incomparable` | tool metadata uses a different vocabulary from the managed list (Intercom: permission display names) |
| `no_info` | the tool declares no scopes |

A candidate gap gets two more labels:

* `tier = admin` when every way to meet the missing clause needs an admin, tenant, team or enterprise scope
  (Slack `admin.*`, Dropbox team `members.*`/`groups.*`, Power BI `Tenant.*`, GitHub `admin:org`, Zoom `:admin`...).
  Leaving those off a consumer-facing managed app is usually a choice, so they are counted apart.
* `needs_check = true` when a **heuristic** rule (section 3) would have closed the gap. These are not counted
  as firm candidates.

## 2. Rules that ARE applied (documented by the provider)

Matching is case-insensitive and trims whitespace. Space-joined scope strings in tool metadata
(Capsule `"read write user_preference"`) are split into separate required scopes when every part looks like a scope id.

### Microsoft Graph and Power BI (provider_rules/microsoft.md)
| ID | Rule | Example |
|---|---|---|
| M0 | Same permission with or without the resource URL prefix (`https://graph.microsoft.com/`, `https://analysis.windows.net/powerbi/api/`) | `Dataset.Read.All` = `https://analysis.windows.net/powerbi/api/Dataset.Read.All` |
| M1 | `X.ReadWrite[.c]` covers `X.Read[.c]`; `X.Read` covers `X.ReadBasic` | `Tasks.ReadWrite` covers `Tasks.Read` |
| M2 | `X.Read.All` / `X.ReadWrite.All` cover the un-suffixed `X.Read` / `X.ReadWrite` | `Files.ReadWrite.All` covers `Files.ReadWrite` |
| not applied | `Mail.ReadWrite` never covers `Mail.Send`; `Files.ReadWrite.AppFolder` never covers `Files.*`; `.Shared` is its own constraint | Microsoft says so explicitly |

Source tables: every Graph API page has a "Least privileged / Higher privileged permissions" table, e.g.
https://learn.microsoft.com/en-us/graph/api/todotasklist-list-tasks and the naming pattern at
https://learn.microsoft.com/en-us/graph/permissions-overview.

### Google (provider_rules/google.md)
| ID | Rule |
|---|---|
| G1 | Short names are expanded: `gmail.send` = `https://www.googleapis.com/auth/gmail.send`; `email`/`profile` = `userinfo.email`/`userinfo.profile` |
| G3 | `X` covers `X.readonly` (and `X.metadata.readonly`) |
| G4 | `drive`, `calendar`, `spreadsheets`, `documents`, `presentations`, `youtube`, `tasks` cover their own `X.*` sub-scopes (Google's scope tables describe the base scope as full access to that product) |
| G5 | `youtube.force-ssl` covers `youtube` and `youtube.readonly` |
| G6 | `gmail.modify` covers `gmail.readonly`, `gmail.compose`, `gmail.send`, `gmail.insert`, `gmail.labels`, `gmail.metadata`; `gmail.compose` covers `gmail.send` |
| G7 | `cloud-platform` covers BigQuery and Cloud Storage scopes; `analytics.edit` covers `analytics.readonly` |

Not applied on purpose: `https://mail.google.com/` covering every `gmail.*` scope. Google's Discovery
document shows it fails the Gmail settings-write methods (`settings.basic`, `settings.sharing`), so string
prefix logic is wrong for Gmail (google.md, pitfall P1). It is a heuristic (H3) instead.

### Slack (provider_rules/slack.md)
No implications at all. Slack documents no scope hierarchy: `chat:write` does not include `chat:read`,
`channels:*` says nothing about `groups:*`. Exact match only. Each managed app (Legacy = default,
Standard = opt-in) is checked on its own.

### GitHub (provider_rules/github_gitlab_atlassian.md; https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps)
`repo` covers `repo:status`, `repo_deployment`, `public_repo`, `repo:invite`, `security_events`;
`admin:org` > `write:org` > `read:org`; `admin:public_key` > `write:public_key` > `read:public_key`;
`admin:repo_hook` > `write:repo_hook` > `read:repo_hook`; `admin:gpg_key` > `write:gpg_key` > `read:gpg_key`;
`user` covers `read:user`, `user:email`, `user:follow`; `write:packages` covers `read:packages`;
`project` covers `read:project`; `write:discussion` covers `read:discussion`.

### Atlassian (Jira, Confluence)
Exact match only. Atlassian lists `read:*` and `write:*` separately and does not say write includes read.

### Bitbucket (https://developer.atlassian.com/cloud/bitbucket/rest/intro/)
`repository:write` → `repository`; `pullrequest` → `repository`; `pullrequest:write` → `pullrequest`, `repository:write`;
`project` → `repository`; `issue:write` → `issue`; `snippet:write` → `snippet`.
`repository:admin` and `project:admin` imply nothing (the docs say so).

### Zoho (all Zoho toolkits)
`<Service>.fullaccess.all` covers every scope of that service; `<prefix>.ALL` covers `<prefix>.<anything>`
(e.g. `ZohoCRM.modules.ALL` covers `ZohoCRM.modules.leads.READ`).

### Other providers (provider_rules/other_long_tail.md, crm_salesforce_hubspot_zoho.md)
| Toolkit | Applied rule |
|---|---|
| Stripe | `read_write` covers `read_only` (Connect OAuth) |
| Contentful | `content_management_manage` covers `content_management_read` |
| Meta Ads | `ads_management` covers `ads_read` |
| Salesforce | `full` covers `api`, `web`, `chatter_api`, `visualforce`...; `api` covers `chatter_api`; `web` covers `visualforce` |
| Supabase | legacy `all` covers every Management API scope |
| Calendly | `X:write` covers `X:read` (Calendly documents this) |
| Crowdin | bare `X` covers `X.read` |
| Todoist | `data:read_write` covers `data:read` and `task:add` (Todoist: "This scope includes task:add and data:read") |
| Webex | `spark:all` covers `spark:*` (full access to the user's Webex account) |
| Dynamics 365 | `user_impersonation` = `https://{org}.api.crm.dynamics.com/user_impersonation` |
| Everyone else | exact match only |

## 3. Heuristics that are NOT applied (they set `needs_check`)

| ID | Heuristic | Why it is not trusted |
|---|---|---|
| H1 | Write covers read for `:write`/`.write`/`:read-write`/`_write`/`:full` patterns | true for some providers (Calendly, Pipedrive), false for others (Slack, Atlassian, Zendesk, HubSpot objects) |
| H2 | A bare/area scope covers its sub-scopes (`project` → `project.source`) | not documented for Crowdin, Roam, Todoist... |
| H3 | `https://mail.google.com/` covers `gmail.*` | false for Gmail settings writes |
| H4 | Google base scope covers anything with that prefix | false for `contacts` vs `contacts.other.readonly` |
| H5 | Microsoft `Directory.*`, `Group.*`, `Sites.*` cover `User.*`, `Tasks.*` (Planner), `Files.*` | true only on some endpoints (Planner yes, To Do no) |
| H6 | `/.default` (SharePoint, Dynamics) = whatever is configured on the app registration | can't be read from outside; console-defined |
| H7 | Atlassian `write:X` covers `read:X` | not documented |
| H8 | A space-joined value (Capsule `read write user_preference`) | it is one of several accepted scope strings, not a list of required scopes (validation row 15) |
| H9 | Slack bot toolkit needing `channels:write` while the app has `channels:join`/`channels:manage` | metadata lists the user-token scope; bots use join/manage (row 19) |
| H10 | Figma `files:read` vs granular `file_*` scopes; Prisma `workspace:admin` umbrella | deprecated / single-scope providers (row 5) |

## 4. Known false-positive sources (checked in VALIDATION.md)

1. Tool metadata can be wrong or over-broad (it lists scopes the endpoint does not need).
2. Public data: some endpoints work with no scope for public resources (Hugging Face public repos, GitHub public org data), so a "gap" may only bite on private data.
3. Provider-side app settings: Box, Monday, Asana, Intercom set scopes in the developer console, not in the request. These are reported as unknown, never as gaps.
4. `scopes.available` is what Composio publishes; the live consent screen was not opened (that needs a connection, which this read-only key can't create).
