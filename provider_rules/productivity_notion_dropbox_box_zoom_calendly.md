# Provider scope rules: productivity, files, meetings, social

Written 29 Nov 2026 for the scope-gap scanner (do Composio tools need scopes the managed app does not request?).
"Managed" column = `composioManagedAuthSchemes` in `raw/toolkits_docs.json`. "Avail" = `composio_managed_auth[].scopes.available` in `raw/toolkits/<slug>.json`. Tool counts from `raw/tools/<slug>_p*.json`.
"Docs say" lines were read this session from the cited official page. Lines marked **UNVERIFIED** are not confirmed by a doc fetched today; the scanner must not depend on them.

## 0. Summary table

| Toolkit | Managed | Scope model | Implication rule (cited) | Scanner action |
|---|---|---|---|---|
| notion | yes | Capabilities set on the integration, no OAuth `scope` param | n/a | **Skip** (N/A); report "capability-based" |
| dropbox | yes | Flat scopes `object.action` | None documented; exact match | Exact match per tool; team scopes are a separate app class |
| box | yes | App scopes set in Developer Console; URL `scope` can only narrow | `root_readwrite` covers download ("Necessary to download files") | Avail list is empty: cannot compare, mark "console-defined" |
| zoom | yes | Classic (`meeting:read`) or granular (`meeting:read:meeting[:admin\|:master]`) | No cross-model implication documented | Compare within one model only |
| calendly | yes | `domain:read/write` | `:write` includes `:read` (docs) | Apply write->read; treat `default` as legacy full access |
| asana | yes | `resource:action` or `default` (Full permissions) | `default` = Full permissions; cannot mix with specific scopes | `default` tool tag = needs Full-permission app |
| clickup | yes | No OAuth scopes; user picks Workspaces | n/a | **Skip**; 0 of 163 tools carry scopes |
| airtable | yes | `resource:action` | None documented; exact match | Exact match |
| figma | yes | `resource:action`; `files:read` deprecated broad scope | `files:read` covers files, versions, comments, components, styles, webhooks (docs) | Treat `files:read` as superset of the granular read scopes listed |
| miro | yes | `resource:action` | None documented | Exact match; **UNVERIFIED** write->read |
| discord | yes | Flat scopes | None; `email` adds a field to `/users/@me` | Exact match; flag `messages.read` as RPC-only |
| linkedin | yes | OIDC `openid profile email` + product scopes (`w_member_social`) | None | Exact match; old `r_liteprofile` = legacy |
| reddit | yes | Flat scopes (`identity`, `read`, `submit`...) | None | Exact match; refresh needs `duration=permanent`, not a scope |
| twitter (X) | **no** (not managed) | Flat scopes | None; endpoints list read scopes *alongside* write | Out of scope for managed scan |
| spotify | **no** (not managed) | Flat scopes | None documented | Out of scope for managed scan |

## 1. Notion
| Item | Rule |
|---|---|
| Model | "The configuration form groups permissions for content, comments, and user information": Read / Update / Insert content; comment read/insert; No user information / User information without email / with email. Set on the integration, not requested per authorization. |
| Access also needs sharing | A connection "can read and write to both that resource and its children" only once added to a page; scope cannot express this. |
| Scanner | Mark **N/A**. A tool failing with 403 / `restricted_resource` is a capability or page-sharing issue, not a scope gap. |
| Pitfall | "Insert content" alone does not allow reading (docs example: bring-in-only apps need only Insert). Do not infer read from insert. |
Source: https://developers.notion.com/reference/capabilities

## 2. Dropbox
| Item | Rule |
|---|---|
| Find endpoint scope | Every endpoint page shows **"Required scope:"** (e.g. upload `files.content.write`, download `files.content.read`, list_folder `files.metadata.read`, delete_v2 `files.content.write`, create_shared_link_with_settings `sharing.write`, get_current_account `account_info.read`). |
| Missing scope error | `AuthError.missing_scope` with field `required_scope` ("The required scope to access the route"). Use it to confirm a gap live. |
| Write implies read? | **Not documented.** Each route names one scope. Treat exact match only. **UNVERIFIED:** the App Console auto-ticks dependent scopes (e.g. content -> metadata); check the granted `scope` string in a token response rather than assume. |
| Narrowing | `scope` param = subset of Permissions tab; omitted = all. `include_granted_scopes=user` returns previously granted scopes too. Refresh can request a subset. |
| Managed avail | `account_info.read/write, files.metadata.*, files.content.*, file_requests.*, sharing.*, contacts.*, openid, email, profile`. |
| Pitfall: team scopes | 15 tools carry `members.write` (also `team_data.member` etc.). These are Business/team scopes; a user-app managed client cannot hold them. Report as "team-app only", not as a plain missing scope. |
Sources: https://docs.dropboxapi.com/dropbox-api/docs/oauth ; https://docs.dropboxapi.com/dropbox-api/docs/get-started/authorization.md ; https://docs.dropboxapi.com/dropbox-api/api-reference/user-endpoints/files/upload.md (and siblings)

## 3. Box
| Item | Rule |
|---|---|
| Model | Scopes set in Developer Console; authorize-URL `scope` can only restrict ("When the scope parameter is omitted the application will use the scopes that were set"). |
| Implication | `root_readwrite`: "write access ... download content ... Necessary to download files and folders." So readwrite covers readonly needs; `root_readonly` does **not** allow download. `manage_enterprise` is "a complete superset of both Manage users and Manage groups". |
| Dependencies | `manage_data_retention`, `manage_legal_holds` depend on `enterprise_content` (on request only). `sign_requests.readwrite`, `manage_triggers` require read/write. |
| Two-gate rule | "A call succeeds only when both the app's scopes and the authenticated user's permissions allow the action." Enterprise scopes also need an Admin/Co-Admin token. |
| Scanner | Managed avail list is **empty** (console-defined). Cannot compute a gap from Composio data; flag tools needing `enterprise_content`, `manage_data_retention`, `manage_legal_holds`, `manage_enterprise_properties` as "admin/on-request, likely to fail for normal users". |
Source: https://developer.box.com/guides/api-calls/permissions-and-errors/scopes

## 4. Zoom
| Item | Rule |
|---|---|
| Two models | Classic: "Existing apps will continue to use the previously available macro scopes, now called classic scopes" (`meeting:read`, `meeting:write`, `user:read`, `*:admin`). Granular: `<product>:<action>:<object>` with optional `:admin` (account-wide) and `:master` (sub-accounts, `/ma/` routes). |
| Find endpoint scope | Granular reference table maps endpoint -> scopes, e.g. Get a user's token `user:read:token` or `user:read:token:admin`; MA Get a meeting `meeting:read:meeting:master`; Get a user (MA) `user:read:user:master`. Classic page lists "Associated API" per scope. |
| Implication | Endpoint lists alternatives (user-level OR `:admin`): treat as any_of. No doc says classic `meeting:read` satisfies granular `meeting:read:meeting`; do not cross-map. |
| Pitfalls | `:master` scopes only for Master Account routes, ignore for normal users. `:admin` needs admin install. No cached tools/toolkit file yet: fetch before scanning. |
Sources: https://developers.zoom.us/docs/integrations/oauth-scopes-granular/ ; https://developers.zoom.us/docs/integrations/oauth-scopes/

## 5. Calendly
| Item | Rule |
|---|---|
| Implication | "A `:write` scope implicitly includes the corresponding `:read` scope within the same domain." Apply write->read. |
| Legacy | Legacy apps/tokens "retain full access to available endpoints by default"; new apps get nothing until scopes are requested. |
| Find scope | Each endpoint reference has a "Required scopes" section. Missing scope -> 403 insufficient permissions. |
| Pitfall | 31 of 53 Composio tools are tagged `default`. Managed avail is empty. If the managed app is legacy (full access), there is no gap; if it is a new scoped app, every `default` tool is ambiguous. Report as "unscoped tag", not a gap. |
Source: https://developer.calendly.com/scopes

## 6. Asana
| Item | Rule |
|---|---|
| Model | `<resource>:<action>` (`tasks:read`, `tasks:write`, `tasks:delete`). `default` = Full permissions, used "If no scopes are specified". |
| Mixing | Full-permission apps cannot request specific scopes (fix: drop `scope` or `scope=default`). Scoped apps "must specify scopes"; unregistered -> `forbidden_scopes`. |
| Implication | Not documented between read/write/delete; exact match. `opt_fields` beyond defaults without scope -> 403. |
| Pitfall | 137 of 247 tools tagged `default`; managed avail empty. A `default` tool on a granular-scoped app would fail; on a Full-permission app everything passes. Determine the managed app's mode first. |
Sources: https://developers.asana.com/docs/oauth-scopes ; https://developers.asana.com/docs/oauth

## 7. ClickUp
No OAuth scopes are documented. "Users can authorize one or more Workspaces"; access token "currently does not expire". 0 of 163 tools carry scopes. **Skip**; failures are Workspace-selection issues.
Source: https://developer.clickup.com/docs/authentication

## 8. Airtable
| Item | Rule |
|---|---|
| Scopes | `data.records:read/write`, `data.recordComments:read/write`, `schema.bases:read/write`, `workspacesAndBases:read/write/manage`, `webhook:manage`, `block:manage`, `user.email:read`, `enterprise.*`, `hyperDB.records:*`. |
| Find scope | Scopes page lists endpoints under each scope (e.g. List bases + Get base schema -> `schema.bases:read`; Create/Update/Delete record -> `data.records:write`). |
| Implication | None stated; exact match. Note "Sync CSV data" is under both `data.records:write` and `schema.bases:write` (needs both). |
| Pitfalls | Managed avail lacks `webhook:manage` and `workspacesAndBases:*`: tools for webhooks or collaborators are real gap candidates. `enterprise.*` needs an enterprise admin; report separately. `user.email:read` only adds email to whoami. |
Source: https://airtable.com/developers/web/api/scopes

## 9. Figma
| Item | Rule |
|---|---|
| Deprecated superset | `files:read` "**Deprecated**. Read files, folders, users, versions, comments, components, styles, and webhooks"; "will continue to work". `projects:read`, `project_metadata:read` deprecated for `folders:read`, `folder_metadata:read`. |
| Implication | A tool tagged `files:read` is satisfied by the granular set (`file_content:read`, `file_metadata:read`, `file_versions:read`, `file_comments:read`, `library_*:read`, `webhooks:read`) only if each actual endpoint is covered; map per endpoint, not by name. |
| Pitfalls | 9 tools tagged `files:read`, which the managed app does not list: likely a **stale tag**, not a real gap. Scopes "do not supersede" org/file permissions. `library_analytics:read` (6 tools) not in avail: candidate gap (Enterprise feature). |
Source: https://developers.figma.com/docs/rest-api/scopes/

## 10. Miro
Scopes: `boards:read`, `boards:write`, `identity:read/write`, `team:read/write`, plus Enterprise-only `auditlogs:read`, `organizations:*`, `projects:*`, `boards:export`, etc. Write->read not stated: **UNVERIFIED**, exact match only. Enterprise scopes fail on non-Enterprise plans: report separately. No cached data yet.
Source: https://developers.miro.com/reference/scopes

## 11. Discord
| Scope | Docs |
|---|---|
| `identify` | "allows `/users/@me` without `email`" |
| `email` | "enables `/users/@me` to return an `email`" |
| `guilds` | `/users/@me/guilds` basic info |
| `guilds.members.read` | `/users/@me/guilds/{guild.id}/member` |
| `guilds.join` | join users via `/guilds/{guild.id}/members/{user.id}` (also needs a bot token in that guild) |
| `connections` | `/users/@me/connections` |
| `messages.read` | "for local rpc server api access" only |
Pitfalls: bot-scoped actions (`applications.commands.permissions.update`, role management) use bot tokens or the `discordbot` toolkit; do not count as user-OAuth gaps. `role_connections.write` (3 tools) is not in managed avail: candidate gap.
Source: https://docs.discord.com/developers/topics/oauth2

## 12. LinkedIn
OIDC scopes `openid`, `profile` ("lite profile including their id, name, and profile picture"), `email`; profile via `GET /v2/userinfo`. `r_liteprofile`/`r_emailaddress` are the pre-OIDC names (**UNVERIFIED** deprecation date). Posting needs `w_member_social` (18 tools); `w_organization_social`, `r_organization_social`, `rw_ads` need Community Management / Advertising product approval, so a managed app without them is a product-access gap, not a typo. Email field "may not be included in all responses" even with `email`.
Source: https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2

## 13. Reddit
`scope` is "A space-separated list of scope strings"; full list at https://www.reddit.com/api/v1/scopes; per-endpoint mapping at https://www.reddit.com/dev/api/oauth. Refresh tokens need `duration=permanent` (a parameter, not a scope; unlike X `offline.access`). No implication rules; exact match. (Reddit blocked direct fetch today; scope list itself not re-read.)
Source: https://github.com/reddit-archive/reddit/wiki/OAuth2

## 14. X / Twitter and Spotify (not Composio-managed; reference only)
- X: scopes `tweet.read`, `tweet.write`, `users.read`, `like.write`, `follows.write`, `bookmark.read`, `dm.read/write`, `offline.access`, etc. `offline.access` "causes a refresh token to be issued"; tokens otherwise valid two hours. **Write endpoints also need the read scopes**: POST /2/tweets = `tweet.read tweet.write users.read`; POST likes = `tweet.read users.read like.write`. A scanner must not treat write as implying read here: it is the opposite. Sources: https://docs.x.com/fundamentals/authentication/oauth-2-0/authorization-code ; https://docs.x.com/fundamentals/authentication/guides/v2-authentication-mapping
- Spotify: flat scopes (`user-read-private`, `playlist-modify-public/private`, `user-library-read/modify`...). `playlist-modify-public` and `-private` list the same endpoints but cover different playlist visibility: not interchangeable. Source: https://developer.spotify.com/documentation/web-api/concepts/scopes

## 15. Cross-provider false-positive checklist
1. Placeholder tags (`default` in Asana/Calendly) are not scopes the app can be missing; resolve the app mode first.
2. Deprecated broad scopes (Figma `files:read`) on a tool are usually stale tags; check the endpoint.
3. Team/enterprise/admin scopes (Dropbox `members.*`, Box `enterprise_content`, Airtable `enterprise.*`, Zoom `:admin`/`:master`, Miro Enterprise) belong to a different app class; report separately.
4. Capability or workspace models (Notion, ClickUp) have no scope gap; skip.
5. Empty managed avail (Box, Calendly, Asana) means "unknown", never "everything missing".
6. Only Calendly documents write->read. Box documents readwrite covering download. Everyone else: exact match; X explicitly needs read alongside write.
7. Confirm any flagged gap with the provider's own error (Dropbox `missing_scope.required_scope`, Calendly/Asana 403) before reporting.
