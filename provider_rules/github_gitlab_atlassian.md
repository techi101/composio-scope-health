# Provider rules: GitHub, GitLab, Atlassian (Jira, Confluence, Bitbucket), Linear, Trello

Purpose: let the scope-gap scanner decide whether a tool's required scope is
*covered* by what the Composio managed OAuth app requests, after expanding
provider implication (alias) rules. Written 29 Nov 2026. Official docs were
fetched the same day (raw GitHub docs source, docs.gitlab.com source,
developer.atlassian.com, linear.app/developers). Rows marked **[inferred]** are
not stated verbatim in the docs; never flag a gap on them alone.

## 0. Which of these are Composio managed (catalog `raw/toolkits_public_29nov.json`)

| Toolkit | authSchemes | composioManagedAuthSchemes | In scope? |
|---|---|---|---|
| github | OAUTH2 | OAUTH2 | yes (OAuth-app style scopes, see 1.4) |
| jira | OAUTH2, API_KEY | OAUTH2 | yes |
| confluence | OAUTH2, API_KEY | OAUTH2 | yes |
| bitbucket | OAUTH2 | OAUTH2 | yes |
| linear | OAUTH2, API_KEY | OAUTH2 | yes |
| trello | OAUTH1 | OAUTH1 | yes (3 coarse scopes only) |
| gitlab | not found in the managed catalog snapshot (file was still being written; re-check) | - | rules kept below in case it appears |

Composio data to compare: managed app = `composio_managed_auth[].scopes.available`
plus the auth config default `scopes`; per tool = `scopes` and
`scope_requirements {all_of:[{any_of:[...]}]}` (see `fetch.py` docstring).
Composio KB note: Atlassian caps an app at about 50 scopes and "unsupported or
mismatched scopes can make consent fail" (llms-full.txt, Jira section), so a
managed Jira app may deliberately omit scopes. Also from the same KB: without
`audience=api.atlassian.com`, Atlassian may not honor `offline_access` (no
refresh token).

---

## 1. GitHub

Source: docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps
(fetched from github/docs `content/.../scopes-for-oauth-apps.md`).

### 1.1 Implication table (parent covers child; child never covers parent)

| Parent scope | Covers (stated in docs) |
|---|---|
| `repo` | `repo:status`, `repo_deployment`, `public_repo`, `repo:invite`, `security_events`. Docs: also code, collaborators, repo webhooks, and "manage organization-owned resources including projects, invitations, team memberships and webhooks" |
| `repo` or `public_repo` | repository hooks ("The `repo` and `public_repo` scopes grant full access to repositories, including repository hooks"), so they cover `admin:repo_hook`/`write:repo_hook`/`read:repo_hook` for repo hooks (public only for `public_repo`) |
| `admin:repo_hook` | `write:repo_hook` > `read:repo_hook` |
| `admin:org` | `write:org` > `read:org` |
| `admin:public_key` | `write:public_key` > `read:public_key` |
| `admin:gpg_key` | `write:gpg_key` > `read:gpg_key` |
| `user` | `read:user`, `user:email`, `user:follow` ("this scope includes `user:email` and `user:follow`") |
| `project` | `read:project` |
| `admin:enterprise` | `manage_runners:enterprise`, `manage_billing:enterprise`, `read:enterprise` |
| (no scope) | read-only public info: public repos, public profile, public gists |

Standalone (nothing implies them): `gist`, `notifications`, `workflow`,
`delete_repo`, `admin:org_hook`, `codespace`, `read:audit_log`,
`write:packages`, `read:packages`, `delete:packages`, `offline_access`.
`write:packages`/`read:packages` are listed as separate top-level rows; the
token-creation UI nests them **[inferred]**, so treat `write:packages` as
covering `read:packages` only as a soft match.

Docs normalization rule: "requesting `user,gist,user:email` will result in a
token with `user` and `gist` scopes only" (child dropped when parent granted).
So a granted list missing `user:email` is not a gap if `user` is present.

### 1.2 How to find an endpoint's required scope
1. Live probe: any REST response carries `X-OAuth-Scopes` (token has) and
   `X-Accepted-OAuth-Scopes` ("the scopes that the action checks for").
   A read-only GET with the connected account is the cheapest proof.
2. Docs scope table above plus the REST page for the resource.
3. GitHub App / fine-grained PAT: `X-Accepted-GitHub-Permissions`, e.g.
   `pull_requests=write,contents=read`; `;` separates alternative sets
   (docs: rest/using-the-rest-api/troubleshooting-the-rest-api). Per-endpoint
   table: rest/authentication/permissions-required-for-github-apps.

### 1.3 Worked examples

| # | Tool action (REST) | Needs | Covered by | Gap if managed app has only |
|---|---|---|---|---|
| G1 | List/get private repo, read file contents | `repo` | `repo` | `public_repo` (works on public repos only) |
| G2 | Create/update file in `.github/workflows/*.yml` | `repo` + `workflow` | nothing else; `workflow` is standalone | `repo` alone (push of workflow file rejected) |
| G3 | Create gist | `gist` | `gist` only | `repo,user` |
| G4 | `GET /user/emails` | `user:email` | `user` or `user:email` | `read:user` |
| G5 | List org members incl. private membership / team members | `read:org` | `read:org`, `write:org`, `admin:org` | `repo` (repo covers org-owned projects/teams per docs, so mark soft) |
| G6 | Create org webhook | `admin:org_hook` | `admin:org_hook` only | `admin:org` (does not cover org hooks) |
| G7 | Delete repository | `delete_repo` | `delete_repo` only | `repo` |
| G8 | List notifications / mark thread read | `notifications` | `notifications` (repo also accepted for notifications per REST page; verify with X-Accepted-OAuth-Scopes) | none of the two |
| G9 | Create commit status on private repo | `repo:status` | `repo` or `repo:status` | `public_repo` (public only) |
| G10 | Projects (v2) write via GraphQL | `project` | `project` | `read:project` |
| G11 | Code scanning alerts | `security_events` | `repo` or `security_events` | `public_repo` (public repos only) |

### 1.4 GitHub App vs OAuth app (for Composio)
- Composio's managed GitHub scheme is `OAUTH2` and its custom-auth docs
  example creates `"name": "My GitHub App"` with `client_id`/`client_secret`
  (llms-full.txt ~line 26409). If the managed app is a GitHub App, user tokens
  have **no OAuth scopes** (`X-OAuth-Scopes` empty) and access is set by the
  app's permissions (`contents`, `issues`, `pull_requests`, `workflows`,
  `administration`, `members`...) intersected with the user's own access
  ("if the app was granted permission to write the contents ... but the user
  can only read the contents, then the user access token can only read",
  choosing-permissions-for-a-github-app). Scanner rule: if
  `scopes.available` is empty or permission-shaped (`x=read`), switch to the
  permission model; do not compare against OAuth scope strings.
- GitHub App permission levels: `write` includes `read` **[inferred from UI
  levels none/read/write/admin]**; "Repository creation" is a narrower
  alternative to "Administration" (docs).

### 1.5 False-positive pitfalls
- Public resources need no scope; a tool tagged `repo` that only hits public
  data is not a real gap for public use. Flag as "private-repo only".
- Org "OAuth app access restrictions" and SAML SSO return 403/404 with the
  right scopes. GitHub returns 404, not 403, for missing auth on private
  resources (troubleshooting doc). Do not read a 404 as a scope gap.
- Users can edit granted scopes during consent ("users can edit their
  scopes"), so the granted list can be smaller than the requested list. Compare
  against the managed request, not one account.
- `workflow` gap only fires when the target path is under `.github/workflows/`
  and the file differs from one on another branch (docs exception).

---

## 2. GitLab (rules only; not in the managed snapshot)

Source: docs.gitlab.com/integration/oauth_provider (scope table, fetched from
gitlab-org/gitlab `doc/integration/oauth_provider.md`).

| Scope | Grants (docs) | Implied by |
|---|---|---|
| `api` | "complete read/write access to the API, including all groups and projects, the container registry, the dependency proxy, and the package registry" | - |
| `read_api` | read access to the API, groups, projects, registries | `api` |
| `read_user` | read-only `/user` and read-only `/users` endpoints | `api`, `read_api` **[inferred: both are API-wide]** |
| `read_repository` | read-only private repos via Git-over-HTTP **or the Repository Files API** | `write_repository` (read-write), `api` for the Files API **[inferred]** |
| `write_repository` | read-write via Git-over-HTTP "(not using the API)" | - |
| `read_registry` / `write_registry` | container registry; "need both read and write access to push images" | `api` covers registry |
| `sudo`, `admin_mode` | act as any user / as admin (admin users only) | not implied by `api` |
| `openid`, `profile`, `email` | OIDC identity | - |

Examples: GL1 create a commit via REST `POST /projects/:id/repository/commits`
needs `api`; `write_repository` does **not** cover it (Git-over-HTTP only).
GL2 list issues needs `read_api` or `api`. GL3 get raw file via Files API:
`read_repository`, `read_api` or `api`. GL4 `/user` needs `read_user` (or
`read_api`/`api`).
Pitfalls: `api` is the common single request, so most tools pass; the real
gap pattern is a managed app requesting only `read_api` while write tools ship.
Self-managed instances can differ by version.

---

## 3. Atlassian: Jira Cloud

Source: developer.atlassian.com/cloud/jira/platform/scopes-for-oauth-2-3LO-and-forge-apps/

Rules quoted from the page:
- "When choosing your scopes, the recommendation is to use classic scopes."
  Granular: "Use these scopes only when you can't use classic scopes."
- "It's recommended that you use less than 50 scopes in an application."
- "Some scopes automatically imply that the app is granted other scopes."
- "Jira permissions also control access to data and aren't overridden by
  scopes" (e.g. no Browse projects permission, so Get project fails even with
  `manage:jira-project`).

### 3.1 Classic scopes
| Scope | Covers (docs summary) |
|---|---|
| `read:jira-work` | read project and issue data, search, attachments, worklogs |
| `write:jira-work` | create/edit/delete issues, comments, worklogs |
| `read:jira-user` | user info, emails, avatars |
| `manage:jira-project` | project settings, versions, components |
| `manage:jira-configuration` | admin: create projects, custom fields, workflows, link types |
| `manage:jira-webhook` | dynamic webhooks |
| `offline_access` | refresh token (Atlassian 3LO; needs `audience=api.atlassian.com`) |

Do **not** treat `write:jira-work` as covering `read:jira-work`; Atlassian
lists them separately and REST ops name the exact classic scope. Most read
ops list `read:jira-work` only **[inferred: no stated write-implies-read rule]**.

### 3.2 How to find an op's required scope
Each REST v3 operation page has "OAuth 2.0 scopes required" with a **Classic**
line and a **Granular** line. Requirement = (all classic listed) OR (all
granular listed). Model it as `any_of[ all_of(classic), all_of(granular) ]`.
Jira's `GET /rest/api/3/myself` (Get current user) is a cheap live check.

---

## 4. Atlassian: Confluence Cloud

Source: developer.atlassian.com/cloud/confluence/scopes-for-oauth-2-3LO-and-forge-apps/
Same classic-first and <50 guidance as Jira.

| Classic scope | Note from docs |
|---|---|
| `read:confluence-content.all` | full body with expansions; "not a substitute for `read:confluence-space.summary`" |
| `read:confluence-content.summary` | content without expansions; same not-a-substitute note |
| `search:confluence` | CQL search; "not a substitute for read:confluence-space.summary or read:confluence-content.summary" |
| `read:confluence-space.summary`, `write:confluence-space` | spaces |
| `write:confluence-content` | create pages, blogs, comments |
| `write:confluence-file` | upload attachments |
| `readonly:content.attachment:confluence` | download attachments |
| `read:confluence-props` / `write:confluence-props` | content properties |
| `read:confluence-content.permission`, `read:confluence-user`, `read:confluence-groups`, `write:confluence-groups`, `manage:confluence-configuration` | as named |

Key no-alias rule (verbatim notes above): `content.all` does **not** cover
`space.summary`; `search:confluence` covers neither summary scope.
Confluence REST **v2** operations list granular scopes (e.g.
`read:page:confluence`, `write:page:confluence`) **[verify per op; v1 ops
list classic]**. A managed app with only classic scopes plus v2-based tools
is the most likely real Confluence gap.

---

## 5. Bitbucket Cloud (OAuth 2.0 consumer scopes)

Source: developer.atlassian.com/cloud/bitbucket/rest/intro/ ("Bitbucket OAuth
2.0 scopes"). Forge/API-token scopes (`read:repository:bitbucket`...) are a
different set and "do not implicitly grant access to other scopes".

| Scope | Implies (docs) | Explicitly does NOT imply |
|---|---|---|
| `repository:write` | `repository` | pull requests API |
| `repository:admin` | - | `repository`, `repository:write` |
| `repository` | - | pull requests |
| `pullrequest` | `repository` | - |
| `pullrequest:write` | `pullrequest`, `repository:write` | - |
| `project` | `repository` (read on all repos in project) | - |
| `project:admin` | - | `project`, `repository:write` |
| `project:write` | deprecated, replaced by `project:admin` | - |
| `issue:write` | `issue` | repository access |
| `issue`, `wiki` | nothing | repository access |
| `snippet:write` | `snippet` | - |
| `webhook` | read of existing subscriptions without other scopes | creating an issue webhook also needs `issue` |
| `pipeline:write` | (read) **[inferred]** | variables (`pipeline:variable`) |
| `account`, `account:write`, `email`, `runner`, `runner:write`, `repository:delete` | as named | - |

---

## 6. Linear

Source: linear.app/developers/oauth-2-0-authentication. Scopes: `read`
("(Default) ... This scope will always be present"), `write`, `issues:create`,
`comments:create`, `timeSchedule:write`, `admin` (user actor only),
`oauth:create`, and app-actor-only `customer:read/write`,
`initiative:read/write`, `customView:read`, `app:mentionable`,
`app:assignable`.
- `read` always present, so a `read`-tagged tool never gaps.
- `write` covers `issues:create` and `comments:create` **[inferred: docs say
  "If your application only needs to create comments, use a more targeted
  scope", i.e. the targeted scopes are subsets of write]**.
- `admin` is never implied by `write`. App-actor-only scopes cannot be
  granted to a user-actor app, so a user-actor managed app plus a
  `customer:*` tool is a structural gap, not a missing checkbox.

## 7. Trello (OAuth 1.0a)

Source: developer.atlassian.com/cloud/trello/guides/rest-api/authorization/.
`scope` = comma list of `read`, `write`, `account`. Read: boards,
organizations; Write: writing boards etc.; Account: "read member email,
writing of member info, and marking notifications read". "Member emails can
only be accessed when the account scope is requested." No implication between
the three. `expiration` (`1hour`, `1day`, `30days`, `never`) matters: an
expiring token looks like a scope failure later.

---

## 8. Combined worked examples (gap verdicts)

| # | Toolkit / action | Required | Managed request (hypothetical) | Verdict |
|---|---|---|---|---|
| 1 | GitHub create workflow file | `repo`,`workflow` | `repo,user` | GAP: `workflow` |
| 2 | GitHub get user emails | `user:email` | `user` | OK (user includes user:email) |
| 3 | GitHub create org hook | `admin:org_hook` | `admin:org` | GAP |
| 4 | GitHub list team members | `read:org` | `admin:org` | OK |
| 5 | Jira create issue | classic `write:jira-work` | `read:jira-work,write:jira-work,offline_access` | OK |
| 6 | Jira create version | `manage:jira-project` | read/write jira-work only | GAP |
| 7 | Jira create custom field | `manage:jira-configuration` | `manage:jira-project` | GAP |
| 8 | Confluence get space | `read:confluence-space.summary` | `read:confluence-content.all` | GAP (docs: not a substitute) |
| 9 | Confluence v2 get page | granular `read:page:confluence` | classic only | GAP if op lists granular only |
| 10 | Bitbucket merge PR | `pullrequest:write` | `pullrequest`,`repository:write` | GAP (merge needs pullrequest:write) |
| 11 | Bitbucket read repo | `repository` | `pullrequest` | OK (pullrequest implies repository) |
| 12 | Bitbucket repo settings | `repository:admin` | `repository:write` | GAP |
| 13 | Bitbucket read repo | `repository` | `repository:admin` | GAP (admin does not imply read) |
| 14 | Linear create comment | `comments:create` | `read,write` | OK [inferred] |
| 15 | Trello get member email | `account` | `read,write` | GAP |
| 16 | GitLab create commit via API | `api` | `read_api,write_repository` | GAP |

## 9. Scanner false-positive checklist
1. Expand implications (tables above) before diffing; also expand the
   tool's own `any_of` alternatives.
2. Normalize case and separators: GitHub/Linear/Trello comma or space,
   Atlassian space-separated; Atlassian scope strings contain `:` and `.`.
3. Jira/Confluence: a requirement satisfied by the classic set OR the granular
   set is met; do not demand both.
4. Tools whose scopes come from Composio metadata may be over-declared (e.g.
   every GitHub tool tagged `repo`). Confirm high-severity gaps with the
   provider's own signal (`X-Accepted-OAuth-Scopes`, op doc page).
5. Provider-side permissions (Jira project permissions, GitHub org access
   restrictions, Bitbucket workspace roles, user role in GitLab) can fail a
   call with full scopes; those are not scope gaps.
6. Identity-only scopes (`offline_access`, `openid`, `read:me`, `email`) are
   connection plumbing; report separately from tool gaps.
7. Mark rows that rest on **[inferred]** rules as "needs live check".
