# Microsoft provider rules (scope-gap scanner)

Checked 29 Nov 2026 against learn.microsoft.com (pages fetched with `?accept=text/markdown`, permission rows grepped).
Covers Microsoft Graph toolkits (Outlook, Teams, OneDrive, SharePoint, To Do, Planner, Excel, Word, PowerPoint,
Microsoft 365 / Entra users and groups) plus the non-Graph resources Power BI, Azure DevOps and Dynamics 365.
Which of these Composio runs as a *managed* OAuth app was not checked here; confirm per toolkit from the scanner's raw data.

Short forms:
- `A:<slug>` = `https://learn.microsoft.com/en-us/graph/api/<slug>?view=graph-rest-1.0` (each page has a **Permissions** table)
- `OV` = https://learn.microsoft.com/en-us/graph/permissions-overview
- `REF` = https://learn.microsoft.com/en-us/graph/permissions-reference
- `OIDC` = https://learn.microsoft.com/en-us/entra/identity-platform/scopes-oidc
- `SEL` = https://learn.microsoft.com/en-us/graph/permissions-selected-overview
- `AC` = https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-auth-code-flow
- `ATC` = https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference

## 1. Scope model and implication rules

**Core rule for the scanner:** Graph has no machine-readable scope hierarchy. The authoritative "covers" relation is
per endpoint: a granted permission P satisfies endpoint E iff P appears in E's *Least privileged* OR *Higher privileged*
column for the matching permission type (OV "Choose the permission or permissions marked as least privileged ... Use a
higher privileged permission ... only if your app requires it", printed on every A: page). The generic rules below are
heuristics for when the table is not loaded; the table always wins.

| # | Rule | Holds? | Citation |
|---|---|---|---|
| R1 | Name pattern is `{resource}.{operation}.{constraint}`; operation is `Read`, `ReadBasic`, `ReadWrite`, `Create`, `Manage`, `Migrate`; constraint `All`, `AppFolder`, `OwnedBy`, `Selected`, `Shared`, `Hidden` | Yes | OV "Permissions naming pattern" |
| R2 | `X.ReadWrite` covers `X.Read` (ReadWrite = "read, create, update, and delete") | Yes, as heuristic | OV naming table; confirmed in tables e.g. A:todotasklist-list-tasks (Tasks.Read; higher Tasks.ReadWrite), A:user-list-contacts (Contacts.Read; higher Contacts.ReadWrite) |
| R3 | `X.Read` covers `X.ReadBasic` | Yes, as heuristic | A:user-list-messages (Mail.ReadBasic; higher Mail.ReadWrite, Mail.Read); A:user-list-calendarview (Calendars.ReadBasic; higher Calendars.Read, Calendars.ReadWrite) |
| R4 | `X.Read.All` / `X.ReadWrite.All` covers the un-suffixed `X.Read` / `X.ReadWrite` | Yes, as heuristic | A:driveitem-list-children (Files.Read; higher Files.ReadWrite, Files.Read.All, Files.ReadWrite.All); A:user-list-people (People.Read; higher People.Read.All) |
| R5 | No constraint = only data owned by the signed-in user; delegated `.All` = everything the *user* can already reach, not tenant-wide | Yes | OV naming table ("When undeclared, the default constraint is limited to data that's owned by the signed-in user"); OV delegated example "Files.Read.All ... can only read all files in the organization that Tom can already access" |
| R6 | Application `.All` = all data in tenant, no user | Yes | OV "Application permissions ... can access *any* data that the permission is associated with" |
| R7 | Delegated and application permissions are separate grants: an application permission never satisfies a delegated call and vice versa. Delegated arrives in token claim `scp`, application in `roles` | Yes | OV "Permission types"; ATC `scp` ("Only included for user tokens"), `roles` ("client credential flow uses this ... in place of user scopes") |
| R8 | `Directory.Read.All` / `Directory.ReadWrite.All` cover most `User.*`, `Group.*`, `GroupMember.*` reads; `Directory.AccessAsUser.All` is the highest delegated permission | Mostly | A:user-get (User.Read; higher includes User.Read.All, Directory.Read.All, Directory.ReadWrite.All); OV "Directory.AccessAsUser.All ... highest privileged delegated ... Directory.Read.All is the highest privileged read-only" |
| R9 | `User.ReadBasic.All` is a subset of `User.Read.All` (display name, names, email, photo only) | Yes | REF `User.ReadBasic.All`; A:user-get lists both as higher than User.Read |
| R10 | `Group.Read.All`/`Group.ReadWrite.All` cover Planner `Tasks.Read`/`Tasks.ReadWrite` for Planner endpoints only (not To Do) | Yes | A:planner-list-tasks (Tasks.Read; higher Tasks.ReadWrite, Group.Read.All, Group.ReadWrite.All); A:todotasklist-list-tasks (only Tasks.ReadWrite higher) |
| R11 | `Sites.Read.All`/`Sites.ReadWrite.All` cover `Files.*` on drive endpoints (work/school only) | Yes | A:driveitem-list-children, A:driveitem-put-content |
| R12 | **Exception:** `Mail.ReadWrite` does NOT include sending; `Mail.Send` is separate | Yes | REF `Mail.ReadWrite` "Does not include permission to send mail."; A:user-sendmail (Mail.Send; higher "Not available") |
| R13 | **Exception:** `Files.ReadWrite.AppFolder` is limited to the app's own folder; never covers `Files.Read`/`Files.ReadWrite` | Yes | REF `Files.ReadWrite.AppFolder`; OV constraint `AppFolder` |
| R14 | `Sites.Selected` (and `Lists.SelectedOperations.Selected`, `ListItems...`, `Files.SelectedOperations.Selected`) grants **nothing** until a per-resource permission is assigned; delegated and application both exist | Yes | SEL: "all Selected scopes now support delegated and application modes"; "an application consented for Lists.SelectedOperations.Selected would initially have no access"; "All three steps must be completed" |
| R15 | `openid`, `profile`, `email`, `offline_access` are OIDC scopes, not Graph data permissions; they never satisfy a Graph endpoint | Yes | OIDC "OpenID Connect scopes" |
| R16 | `offline_access` must be requested explicitly on v2.0 to get a refresh token | Yes | OIDC "`offline_access` scope": "your app must explicitly request the `offline_access` scope, to receive refresh tokens" |
| R17 | `User.Read` is the least privileged permission for the signed-in user's own profile (`/me`) and for `/me/memberOf` | Yes | A:user-get; A:user-list-memberof (delegated User.Read) |
| R18 | Bare scope = Graph: `User.Read` == `https://graph.microsoft.com/User.Read` | Yes | OIDC "if the resource identifier is omitted in the scope parameter, the resource is assumed to be Microsoft Graph" |
| R19 | `.default` = all permissions already granted/registered for that resource; cannot be mixed with named scopes in one request | Yes | OIDC "The `.default` scope" ("`scope=https://graph.microsoft.com/.default Mail.Read` results in an error") |
| R20 | One access token = one resource. Scopes for Graph, Power BI, DevOps, Dynamics can't share a token (OIDC scopes may be added) | Yes | AC token-request `scope`: "The scopes must all be from a single resource, along with OIDC scopes (`profile`, `openid`, `email`)" |
| R21 | `.Shared` permissions (e.g. `Mail.Read.Shared`, `Calendars.Read.Shared`) are for other users' mailboxes/calendars shared with the user; plain `Mail.Read` covers only own mailbox | Yes (constraint meaning) | OV constraint list `Shared`; R5 |

### Non-Graph Microsoft resources (separate audience, separate scope namespace)

| Toolkit | Scope form | Implication | Citation |
|---|---|---|---|
| Power BI | Power BI REST scopes such as `Dataset.Read.All`, `Dataset.ReadWrite.All`, from the Power BI resource (not Graph) | Each API page lists "Required Scope" alternatives; `Dataset.ReadWrite.All` or `Dataset.Read.All` both satisfy Get Datasets. Service principals ignore scopes ("Scopes are not required if you're using a service principal") | https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/get-datasets ; https://learn.microsoft.com/en-us/rest/api/power-bi/ |
| Azure DevOps | Entra resource `499b84ac-1321-427f-aa17-267ca6975798` (`/.default` or `vso.*`) | Documented inheritance column: `vso.code_write` includes `vso.code`, `vso.code_manage` includes `vso.code_write`, `vso.code_full` includes `vso.code_manage`; `vso.work_write` includes `vso.work`, `vso.work_full` includes `vso.work_write`. Legacy Azure DevOps OAuth: no new registrations since April 2025, full deprecation in 2026 | https://learn.microsoft.com/en-us/azure/devops/integrate/get-started/authentication/entra-oauth ; https://learn.microsoft.com/en-us/azure/devops/integrate/get-started/authentication/oauth ("Available scopes", "Scope inheritance") |
| Dynamics 365 / Dataverse | `<environment-url>/user_impersonation` (public client) or `<environment-url>/.default` (confidential) | Single delegated scope; real authorization is Dataverse security roles, so a scope check can only verify presence of `user_impersonation` | https://learn.microsoft.com/en-us/power-apps/developer/data-platform/authenticate-oauth |

## 2. Finding the least privileged delegated permission for a Graph endpoint

Procedure:
1. Map the tool to its Graph HTTP call (method + path). Find the API page (`A:<resource>-<verb>`; the page lists every path variant under "HTTP request").
2. Read the **Permissions** table row "Delegated (work or school account)" (or "personal Microsoft account" if the toolkit supports MSA). Ignore the Application row for user OAuth.
3. Requirement = *least* column. Satisfied-by = least ∪ higher columns. "Not supported." = endpoint cannot be called with that token type at all (a real gap, not a scope gap).
4. Some pages have several tables (e.g. `/me/...` vs `/users/{id}/...`); pick the one for the path the tool uses (A:user-list-memberof has two).

Worked examples (delegated, work/school; all from the cited page this session):

| Tool action | Endpoint | Least privileged | Also satisfied by | Source |
|---|---|---|---|---|
| To Do: create task | `POST /me/todo/lists/{id}/tasks` | Tasks.ReadWrite | none ("Not available") | A:todotasklist-post-tasks |
| To Do: list tasks | `GET /me/todo/lists/{id}/tasks` | Tasks.Read | Tasks.ReadWrite | A:todotasklist-list-tasks |
| Planner: create task | `POST /planner/tasks` | Tasks.ReadWrite | Group.ReadWrite.All (MSA: not supported) | A:planner-post-tasks |
| Planner: list plan tasks | `GET /planner/plans/{id}/tasks` | Tasks.Read | Group.Read.All, Group.ReadWrite.All, Tasks.ReadWrite | A:plannerplan-list-tasks |
| Planner: my tasks | `GET /me/planner/tasks` | Tasks.Read | Tasks.ReadWrite, Group.Read.All, Group.ReadWrite.All | A:planner-list-tasks |
| OneDrive: list folder | `GET /me/drive/items/{id}/children` | Files.Read | Files.ReadWrite, Files.Read.All, Files.ReadWrite.All, Sites.Read.All, Sites.ReadWrite.All | A:driveitem-list-children |
| OneDrive: upload file | `PUT /me/drive/items/{id}/content` | Files.ReadWrite | Files.ReadWrite.All, Sites.ReadWrite.All | A:driveitem-put-content |
| OneDrive: get drive | `GET /me/drive` | Files.Read | Files.Read.All, Files.ReadWrite, Files.ReadWrite.All, Sites.Read.All, Sites.ReadWrite.All, User.Read | A:drive-get |
| Excel: list worksheets | `GET .../workbook/worksheets` | Files.ReadWrite | none; application not supported | A:workbook-list-worksheets |
| Excel: add table | `POST .../worksheets/{id}/tables/add` | Files.ReadWrite | none | A:worksheet-post-tables |
| People: list relevant people | `GET /me/people` | People.Read | People.Read.All | A:user-list-people |
| Places: list rooms/buildings | `GET /places/microsoft.graph.room` | Place.Read.All | Place.ReadWrite.All (MSA: not supported) | A:place-list |
| SharePoint: get site | `GET /sites/{site-id}` | Sites.Read.All | Sites.ReadWrite.All | A:site-get |
| SharePoint: search sites | `GET /sites?search=` | Sites.Read.All | Sites.ReadWrite.All | A:site-search |
| SharePoint: list items | `GET /sites/{id}/lists/{id}/items` | Sites.Read.All | Sites.ReadWrite.All | A:listitem-list |
| SharePoint: list all sites | `GET /sites/getAllSites` | **delegated not supported** | application Sites.Read.All only | A:site-list |
| Groups: my group memberships | `GET /me/memberOf` | User.Read | Directory.Read.All, Directory.ReadWrite.All, GroupMember.Read.All | A:user-list-memberof |
| Groups: list all groups | `GET /groups` | see pitfall P9 | Group.ReadBasic.All, GroupMember.Read.All, Group.Read.All, Group.ReadWrite.All, Directory.Read.All, Directory.ReadWrite.All | A:group-list |
| Teams: joined teams | `GET /me/joinedTeams` | Team.ReadBasic.All | Directory.Read.All, Directory.ReadWrite.All, TeamSettings.Read.All, TeamSettings.ReadWrite.All, User.Read.All, User.ReadWrite.All, others | A:user-list-joinedteams |
| Teams: post channel message | `POST /teams/{id}/channels/{id}/messages` | ChannelMessage.Send | Group.ReadWrite.All | A:channel-post-messages |
| Teams: send chat message | `POST /chats/{id}/messages` | ChatMessage.Send | Chat.ReadWrite, Group.ReadWrite.All | A:chat-post-messages |
| Outlook: list messages | `GET /me/messages` | Mail.ReadBasic | Mail.ReadWrite, Mail.Read | A:user-list-messages |
| Outlook: update message | `PATCH /me/messages/{id}` | Mail.ReadWrite | none | A:message-update |
| Outlook: send mail | `POST /me/sendMail` | Mail.Send | none | A:user-sendmail |
| Outlook: create event | `POST /me/events` | Calendars.ReadWrite | none | A:user-post-events |
| Outlook: calendar view | `GET /me/calendarView` | Calendars.ReadBasic | Calendars.Read, Calendars.ReadWrite | A:user-list-calendarview |
| Outlook: list contacts | `GET /me/contacts` | Contacts.Read | Contacts.ReadWrite | A:user-list-contacts |
| Profile: get me | `GET /me` | User.Read | User.ReadWrite, User.ReadBasic.All, User.Read.All, User.ReadWrite.All, Directory.Read.All, Directory.ReadWrite.All | A:user-get |

## 3. Pitfalls that cause false positives

| # | Pitfall | Scanner handling | Citation |
|---|---|---|---|
| P1 | Prefixed vs bare names: `https://graph.microsoft.com/Mail.Read` and `Mail.Read` are the same permission | Strip the `https://graph.microsoft.com/` prefix before comparing; keep other resource prefixes | OIDC (R18) |
| P2 | Treating a missing `X.Read` as a gap when `X.ReadWrite`, `X.Read.All` or a listed higher permission is granted | Use the endpoint's higher column (Section 2) | every A: page |
| P3 | Flagging `openid`/`profile`/`email`/`offline_access` as "unused" or as covering data | They are sign-in/refresh scopes only; never count toward or against Graph endpoints | OIDC |
| P4 | Expecting Mail.ReadWrite to cover send, or AppFolder to cover Files | These ARE real gaps; do not suppress | REF Mail.ReadWrite; REF Files.ReadWrite.AppFolder |
| P5 | Excel tools that only read still need `Files.ReadWrite`; a "read-only Excel tool with Files.Read" is a true gap, not over-privilege | Use the table, not the verb | A:workbook-list-worksheets |
| P6 | `Sites.Selected` in the requested list does not mean SharePoint tools work (needs per-site assignment); it also isn't listed in most site API tables | Mark as "conditional", not "covered" and not "missing" | SEL |
| P7 | Mixing permission types: an app's registered Application permissions show in the portal but never reach a user token | Compare only delegated grants (`scp`) for user OAuth toolkits | OV; ATC |
| P8 | Endpoints where delegated is "Not supported." (e.g. `getAllSites`; Planner and Teams messaging with personal accounts) | Report as "endpoint unsupported for delegated/MSA", not scope gap | A:site-list; A:planner-post-tasks; A:chat-post-messages |
| P9 | Auto-generated tables can be odd: A:group-list currently shows `Group-NestingSupport.ReadWrite.All` as least privileged for `GET /groups`, while OV names `GroupMember.Read.All` as least privileged for reading groups | Accept any permission in either column; don't hard-code the "least" value as the only valid one | A:group-list; OV best-practices ("GroupMember.Read.All ... least privileged permission to read groups") |
| P10 | Directory-wide permissions are intentionally omitted from some Entra tables | A `Directory.*` grant may still work where not listed; flag as "probably covered" | OV "some of these higher privileged permissions might be intentionally excluded from the table" |
| P11 | Group-member reads return only `id` and `@odata.type` unless User.ReadBasic.All / Directory.Read.All also granted | A tool returning names needs the extra scope; partial data, not a 403 | OV "List group members" paragraph |
| P12 | Cross-resource scopes in one toolkit (Graph + Power BI, Graph + DevOps): one token can't hold both | Check each resource's scopes against its own token; don't flag Graph scopes "missing" from a Power BI token | AC (R20) |
| P13 | `.default` requests: the token holds whatever was previously granted, not a fixed list | Read actual `scp` from a token or the consent grant, not the request string | OIDC ".default" |
| P14 | `scp` can contain preauthorized scopes not grantable in every tenant; admin-consent-only permissions (e.g. `Directory.Read.All`, delegated admin consent = Yes) may be requested but denied | Distinguish "requested" from "granted"; a managed app may avoid admin-consent scopes on purpose | ATC `scp`; REF Directory.Read.All (AdminConsentRequired Yes/Yes) |
| P15 | Mail.ReadBasic covers listing but not body/attachments; a "read email body" tool with only Mail.ReadBasic is a true gap | Treat ReadBasic as subset | REF Mail.ReadBasic ("except body, previewBody, attachments") |
| P16 | Graph scope names are compared case-insensitively in practice (not re-verified this session) | Normalise case before comparing; note as unverified | none found |
