# Provider rules: CRM and support (Salesforce, HubSpot, Zoho, Pipedrive, Intercom, Zendesk, Attio, Close, Freshdesk)

Built 29 Nov 2026 for the scope-gap scanner. Each rule cites the official page read on 29 Nov 2026.
A rule marked **[unverified]** comes from earlier knowledge; its official page was not reachable
this session (Salesforce developer pages returned 403), so check it before use.

## 0. Which toolkits are in scope (Composio managed OAuth)

Source: `raw/toolkits_public_29nov.json` (Composio public toolkit list, 29 Nov 2026).

| Toolkit | authSchemes | composioManagedAuthSchemes | Scan? |
|---|---|---|---|
| salesforce | OAUTH2, S2S_OAUTH2 | OAUTH2 | yes |
| hubspot | OAUTH2, API_KEY | OAUTH2 | yes |
| zoho (CRM) | OAUTH2 | OAUTH2 | yes |
| intercom | OAUTH2 | OAUTH2 | yes (scopes are not visible in the URL, see 4) |
| zendesk | OAUTH2 | OAUTH2 | yes |
| attio | OAUTH2 | OAUTH2 | yes (scopes are not visible in the URL, see 6) |
| pipedrive | OAUTH2, API_KEY | none | no; the customer brings their own app |
| freshdesk | API_KEY | none | no (API keys have no scopes) |
| close | API_KEY | none | no (API keys have no scopes) |

Rule: emit a finding only when the toolkit has a managed OAUTH2 scheme. For bring-your-own-app
toolkits, report "info: customer-configured" and never "gap".

---

## 1. Salesforce

Source: Salesforce Help, *OAuth Tokens and Scopes*,
https://help.salesforce.com/s/articleView?id=xcloud.remoteaccess_oauth_tokens_scopes.htm

| Scope | Grants (quoted or close paraphrase) |
|---|---|
| `api` | "access to the current, logged-in user's account by using APIs, such as REST API and Bulk API 2.0. This scope also allows access to all Connect REST API resources." |
| `chatter_api` | "some Connect REST API resources ... To allow access to all Connect REST API resources, use the `api` scope." |
| `full` | "all data accessible by the logged-in user, and encompasses all other scopes. `full` doesn't return a refresh token." |
| `refresh_token` / `offline_access` | Return a refresh token (the two names mean the same thing). |
| `web` | Use the token on the web; "also includes `visualforce`". |
| `id` (= `profile`, `email`, `address`, `phone`) | Identity URL service. |
| `openid` | OIDC ID token. |
| `wave_api`, `eclair_api` | Analytics (CRM Analytics) REST API and its geodata. |
| `cdp_api`, `cdp_profile_api`, `cdp_query_api`, `cdp_ingest_api` | Data Cloud APIs. |
| `pardot_api` | Account Engagement (Pardot) API. |
| `sfap_api` | api.salesforce.com platform APIs. |
| `custom_permissions`, `visualforce`, `content`, `lightning`, `chatbot_api`, `forgot_password`, `user_registration_api`, `interaction_api` | Special purposes; not needed by data tools. |

### Implication rules
| If granted | Treat as also granted |
|---|---|
| `full` | every scope **except** `refresh_token` |
| `api` | `chatter_api` |
| `web` | `visualforce` |
| `refresh_token` | `offline_access` (and the reverse) |
| `id` | `profile`, `email`, `address`, `phone` |

### Object access comes from the user, not from scopes
`api` gives the token whatever the logged-in user can do. The help page says the token acts "on
behalf of the user". Which sObjects and fields a call can reach depends on the user's profile and
permission sets: the "API Enabled" permission, object CRUD, field-level security, and sharing
**[unverified]**. A scope scan cannot see these, so a `403`/`INSUFFICIENT_ACCESS` or
`INVALID_TYPE` on Account/Opportunity is **not** a scope gap.

### Finding an endpoint's required scope
- REST, SOQL, sObject, Bulk 2.0, Composite, Tooling, Metadata and UI API: `api`.
- `/services/data/vXX.X/connect/...` and `/chatter/...`: `chatter_api` or `api`.
- `/services/data/vXX.X/wave/...`: `wave_api`.
- `/services/oauth2/userinfo`: `openid` or `id`.
- Data Cloud (`/api/v1/...` on the Data Cloud tenant): a `cdp_*` scope.
- Background or long-running tool use: `refresh_token`.

---

## 2. HubSpot

Source: HubSpot docs, *Scopes* (legacy apps page; full table),
https://developers.hubspot.com/docs/apps/legacy-apps/authentication/scopes (last modified 30 Oct 2026).
The newer developer-platform page is https://developers.hubspot.com/docs/apps/developer-platform/build-apps/authentication/scopes.

### Scope families
| Family | Examples |
|---|---|
| CRM objects | `crm.objects.{contacts,companies,deals,line_items,quotes,carts,orders,leads,projects,custom,appointments,courses,listings,services,users,marketing_events,partner-clients,partner-services}.{read,write}`; `crm.objects.owners.read`, `crm.objects.goals.read`, `crm.objects.invoices.read`, `crm.objects.subscriptions.read`, `crm.objects.feedback_submission.read` |
| Sensitive data | `crm.objects.<obj>.sensitive.{read,write}` and `.highly_sensitive.{read,write}` (Enterprise only) |
| Schemas and properties | `crm.schemas.{contacts,companies,deals,custom,line_items,quotes,orders,...}.{read,write}` |
| Lists, import and export | `crm.lists.read/write`, `crm.import`, `crm.export`, `crm.dealsplits.read_write` |
| Older single-word scopes, still current | `oauth`, `tickets`, `tickets.sensitive`, `tickets.highly_sensitive`, `e-commerce`, `automation`, `files`, `forms`, `content`, `timeline`, `hubdb`, `social`, `integration-sync`, `transactional-email`, `marketing-email`, `sales-email-read`, `business-intelligence`, `accounting`, `actions` |
| Settings | `settings.users.read/write`, `settings.users.teams.read`, `settings.users.team.write`, `settings.currencies.read/write`, `settings.billing.write` |
| Other | `conversations.read/write`, `automation.sequences.read`, `automation.sequences.enrollments.write`, `marketing.campaigns.read/write`, `communication_preferences.*`, `cms.*` |

### Implication rules
| If granted | Treat as also granted | Basis |
|---|---|---|
| `crm.objects.{contacts,companies,deals,projects}.write` | the matching `.read` | The doc describes write as "View properties and create, delete, or make changes to ..." |
| any other `.write` (line_items, quotes, leads, custom, ...) | **nothing** | The doc says only "Create, delete, or make changes to", with no "view". Treat as an unknown or soft gap, not a hard gap. |
| `crm.objects.X.read` | **not** `crm.schemas.X.read` | Property definitions (`/crm/v3/properties/X`) are a separate family. |
| `crm.objects.X.read` | **not** `.sensitive.read` | Sensitive properties have their own scopes. |
| `tickets` | ticket object read and write | One scope covers the tickets endpoints. |
| `e-commerce` | products and line items endpoints | "Only Professional and Enterprise accounts can use this scope for the Products API." |
| `oauth` | nothing extra | "Basic scope required for OAuth ... added by default to all public apps." Never report it missing. |

### Older `contacts` scope **[unverified]**
The single `contacts` scope used to cover contacts, companies, deals, engagements and owners. It no
longer appears in the current scope table. HubSpot replaced it with the granular `crm.objects.*`
and `crm.schemas.*` scopes. If a managed app still requests `contacts`, map it to
`crm.objects.{contacts,companies,deals,owners}.read/write` plus `crm.schemas.{contacts,companies,deals}.read`,
and add the finding "info: requests a deprecated scope".

### Finding an endpoint's required scope
HubSpot lists required scopes on every API reference page under "Required Scopes", and in each
API guide under the expandable "Scope requirements" section.
Also: `GET /oauth/v1/access-tokens/{token}` returns the token's `scopes` array **[unverified]**.

### Account-tier trap
Several scopes need a paid tier, for example `automation` (Marketing Pro+), `crm.objects.custom.*`
(Enterprise), and `crm.objects.leads.*` (Sales Pro+). If a tool fails on a lower-tier portal, that
is a plan issue, not a scope gap.

---

## 3. Zoho CRM

Sources: *Scopes*, https://www.zoho.com/crm/developer/docs/api/v8/scopes.html ;
*Multi DC*, https://www.zoho.com/crm/developer/docs/api/v8/multi-dc.html ;
*Access and refresh tokens*, https://www.zoho.com/crm/developer/docs/api/v8/access-refresh.html ;
*Authorization request*, https://www.zoho.com/crm/developer/docs/api/v8/auth-request.html

- Format: `service_name.scope_name.operation_type`, with operation `ALL | CREATE | READ | UPDATE | DELETE`.
  A module-level scope looks like `ZohoCRM.modules.leads.READ`.
- Scopes go in the `scope` parameter of the authorization request (comma-separated). Each token
  "can be used only for the operations defined in the scope".
- Scopes listed: `modules`, `settings.{ALL,territories,custom_views,related_lists,modules,variables,tags,tab_groups,fields,layouts,macros,custom_links,custom_buttons,roles,profiles,currencies}`,
  `users.ALL`, `org.ALL`, `bulk.{ALL,READ,CREATE}`, `coql.READ`, `notifications.{READ,CREATE,UPDATE,DELETE}`.

### Implication rules
| If granted | Treat as also granted | Basis |
|---|---|---|
| `X.ALL` | `X.READ`, `X.CREATE`, `X.UPDATE`, `X.DELETE` | "ALL gives access to perform all operations" |
| `ZohoCRM.modules.ALL` | `ZohoCRM.modules.<any_module>.<any_op>` | "the user has access to all modules" |
| `ZohoCRM.modules.READ` | `ZohoCRM.modules.<any_module>.READ` | same rule, read only |
| `ZohoCRM.settings.ALL` | every `ZohoCRM.settings.<sub>.*` | parent scope |
| `ZohoCRM.modules.*` | **not** `ZohoCRM.coql.READ` | COQL (`/crm/v8/coql`) needs its own scope |
| `ZohoCRM.modules.*` | **not** `ZohoCRM.bulk.*`, `ZohoCRM.settings.fields.*`, `ZohoCRM.users.*`, `ZohoCRM.org.*` | separate families |

### Data centres (the most common false positive)
| DC | Accounts server | API domain |
|---|---|---|
| US | accounts.zoho.com | www.zohoapis.com |
| EU | accounts.zoho.eu | www.zohoapis.eu |
| IN | accounts.zoho.in | www.zohoapis.in |
| AU | accounts.zoho.com.au | www.zohoapis.com.au |
| CN | accounts.zoho.com.cn | www.zohoapis.com.cn |
| JP | accounts.zoho.jp | www.zohoapis.jp |
| CA | accounts.zohocloud.ca | www.zohoapis.ca |

The Multi-DC page names only the EU and CN API domains. The rest follow the same pattern
**[unverified]**. API calls must use the `api_domain` returned with the token ("Use the value in
the api_domain key to make API calls"). A call that goes to the wrong DC fails with an
invalid-token-style error, so do **not** report a scope gap. Sandbox and developer accounts use
`sandbox.zohoapis.*` and `developer.zohoapis.*`.

### Finding an endpoint's required scope
Each Zoho v8 endpoint page has a "Scope" section, for example `ZohoCRM.modules.{module}.{op}`.
Map HTTP methods as GET to READ, POST to CREATE, PUT/PATCH to UPDATE, and DELETE to DELETE.
Upsert (`/upsert`) needs CREATE and UPDATE.

---

## 4. Intercom (managed)

Source: *OAuth scopes*, https://developers.intercom.com/docs/build-an-integration/learn-more/authentication/oauth-scopes

- "You select OAuth scopes when you are configuring OAuth in your Developer Hub." Scopes are **not**
  sent in the authorize URL, so the scanner cannot read them from Composio's redirect.
- Scopes have human-readable names: "Read and list users and companies", "Write users and companies",
  "Read conversations", "Write conversations", "Read tickets", "Write tickets", "Read tags",
  "Write tags", "Read admins", "Read content data", "Read and write custom object instances",
  "Export message data", "Read events", "Write events", and others.
- Implication: none is documented. Treat Read and Write as independent.
- False-positive trap: per the same page, the `token_unauthorized` (403) error concerns the
  installing teammate's conversation access, **not** a missing scope.
- Scanner action: mark the result "unknown (scopes set in the app, not visible)". Report a gap
  only from a live probe.

## 5. Zendesk (managed)

Sources: *OAuth tokens for grant types / Scope*, https://developer.zendesk.com/api-reference/ticketing/oauth/grant_type_tokens/#scope ;
*Creating and using OAuth tokens*, https://developer.zendesk.com/documentation/authentication/creating-and-using-oauth-tokens-with-the-api/

- Broad scopes: `read` ("GET endpoints, including permission to sideload"), `write` ("POST, PUT,
  and DELETE endpoints"), and `impersonate` (admin acting on behalf of end users).
- Resource scopes use `resource:read|write` for tickets, users, organizations, groups, hc, macros,
  triggers, automations, targets, webhooks, apps, brands, custom_objects, dynamic_content,
  requests, satisfaction_ratings, side_conversations, sla_policies, ticket_views,
  ticket_attachments, account_settings, auditlogs (read only), security (read only), zis, and
  themes. Two are write only: `any_channel:write` and `web_widget:write`.

### Implication rules
| If granted | Treat as also granted |
|---|---|
| `read` | every `*:read` |
| `write` | every `*:write` (**not** read: the docs say "To give read and write access ... specify both scopes") |
| `X:write` | **not** `X:read` |

- Trap: an unknown scope string still produces a token, but every call returns `403`. Report
  "invalid scope string", not "missing scope".
- Trap: the token acts with the authorizing user's role. An agent token calling admin endpoints
  (triggers, users:write) gets `403` even with the scope.
- Check the granted scopes with `GET /api/v2/oauth/tokens/current.json`, which returns `scopes`.

## 6. Attio (managed)

Sources: *Authenticating requests*, https://docs.attio.com/rest-api/guides/authentication ;
*Introspect*, https://docs.attio.com/docs/oauth/introspect ; endpoint reference pages.

- Scopes are set in the developer console scopes tab, not in the authorize URL. Use
  `POST /oauth/introspect`, which returns `scope` as a space-separated string.
- The scope pattern is `<area>:read` or `<area>:read-write`. Areas include `record_permission`,
  `object_configuration`, `list_entry`, `list_configuration`, `note`, `task`, `user_management`,
  `webhook`, and `comment`.
- Implication: `X:read-write` covers `X:read` (inferred from the name; the docs do not state it).
- Every endpoint page has "Required scopes", and most need **two or three** scopes, not one.
- Token level: a `user`-level token is "limited to the data and permissions that member has".
  Some endpoints (for example webhooks) accept only workspace-level tokens. A `403` caused by the
  token level is not a scope gap.

## 7. Pipedrive (not managed; reference only)

Source: *Scopes and permissions explanations*, https://pipedrive.readme.io/docs/marketplace-scopes-and-permissions-explanations

- Scopes: `base` (always on), `deals:read/full`, `activities:read/full`, `contacts:read/full`,
  `products:read/full`, `leads:read/full`, `projects:read/full`, `goals:read/full`, `mail:read/full`,
  `webhooks:read/full`, `users:read`, `recents:read`, `search:read`, `admin`,
  `{deal,product,project,contact}-fields:full`, `phone-integration`, `video-calls`,
  `messengers-integration`.
- Implication: `X:full` covers the GET endpoints of `X:read` (the endpoint lists of the full scopes
  include them; `mail:full` "also grants read access"). `search:read` is separate: `deals:read`
  does not cover `/itemSearch`.
- Users accept or deny all scopes together. The `admin` scope can still be limited by the user's
  permission set or visibility group.

## 8. Freshdesk and Close

API key only in Composio (no OAuth scheme), so the scanner skips them. The key carries the user's
role permissions.

---

## 9. Worked examples (tool to required scope to verdict)

| # | Tool (Composio slug style) | Endpoint | Required | Managed app grants (example) | Verdict |
|---|---|---|---|---|---|
| 1 | SALESFORCE_CREATE_ACCOUNT | POST /sobjects/Account | `api` | `api refresh_token` | OK; Account CRUD depends on the user's profile |
| 2 | SALESFORCE_RUN_SOQL | GET /query | `api` | `full` | OK (`full` covers `api`) |
| 3 | SALESFORCE_POST_CHATTER_FEED | POST /chatter/feed-elements | `chatter_api` | `api` | OK (`api` covers `chatter_api`) |
| 4 | SALESFORCE_* long-running | any | `refresh_token` | `full` only | **GAP**: `full` does not return a refresh token |
| 5 | HUBSPOT_CREATE_CONTACT | POST /crm/v3/objects/contacts | `crm.objects.contacts.write` | `crm.objects.contacts.write` | OK |
| 6 | HUBSPOT_LIST_CONTACT_PROPERTIES | GET /crm/v3/properties/contacts | `crm.schemas.contacts.read` | `crm.objects.contacts.read/write` | **GAP**: the objects scopes do not cover schemas |
| 7 | HUBSPOT_GET_LINE_ITEM | GET /crm/v3/objects/line_items/{id} | `crm.objects.line_items.read` (or `e-commerce`) | `crm.objects.line_items.write` | SOFT gap: write is not documented to include read |
| 8 | HUBSPOT_CREATE_TICKET | POST /crm/v3/objects/tickets | `tickets` | `tickets` | OK |
| 9 | HUBSPOT_LIST_WORKFLOWS | /automation/v4/flows | `automation` | none | **GAP**; on Starter portals the cause is the plan, not the scope |
| 10 | ZOHO_GET_LEADS | GET /crm/v8/Leads | `ZohoCRM.modules.leads.READ` | `ZohoCRM.modules.ALL` | OK (`ALL` covers it) |
| 11 | ZOHO_EXECUTE_COQL_QUERY | POST /crm/v8/coql | `ZohoCRM.coql.READ` | `ZohoCRM.modules.ALL` | **GAP** |
| 12 | ZOHO_GET_FIELDS | GET /crm/v8/settings/fields | `ZohoCRM.settings.fields.READ` | `ZohoCRM.settings.ALL` | OK |
| 13 | ZOHO_* on an EU account | www.zohoapis.com | any | correct scope | NOT a scope gap: wrong DC, use `api_domain` |
| 14 | ZENDESK_UPDATE_TICKET | PUT /api/v2/tickets/{id} | `tickets:write` | `read` | **GAP** |
| 15 | ZENDESK_GET_TICKET | GET /api/v2/tickets/{id} | `tickets:read` | `write` | **GAP**: write does not include read |
| 16 | ATTIO_CREATE_RECORD | POST /v2/objects/{o}/records | `record_permission:read-write` + `object_configuration:read` | `record_permission:read-write` only | **GAP** (`object_configuration:read`) |
| 17 | ATTIO_LIST_ENTRIES | POST /v2/lists/{l}/entries/query | `list_entry:read` + `list_configuration:read` | both | OK |
| 18 | ATTIO_CREATE_NOTE | POST /v2/notes | `note:read-write` + `object_configuration:read` + `record_permission:read` | `note:read-write` | **GAP** (2 missing) |
| 19 | INTERCOM_LIST_CONVERSATIONS | GET /conversations | "Read conversations" | not visible | UNKNOWN; needs a live probe |

## 10. False-positive checklist (run before reporting any gap)

1. Is the toolkit's OAUTH2 scheme actually Composio-managed? If not, skip it.
2. Apply the implication tables: Salesforce `full`/`api`, Zoho `ALL` and parent scopes, Zendesk
   broad `read`/`write`, HubSpot write-includes-read for contacts/companies/deals/projects only,
   Attio and Pipedrive read-write/full includes read.
3. Was the error caused by permissions rather than scope? Check Salesforce profiles, permission
   sets and FLS; the Zendesk agent role; the Attio user-level token; the Intercom teammate's inbox
   access; Pipedrive visibility groups.
4. Was it caused by the plan or tier? Check HubSpot Pro/Enterprise scopes and Salesforce editions
   without API access.
5. Was it the host or region? Check the Zoho DC and `api_domain`, and the Salesforce
   `instance_url`.
6. Does the endpoint need several scopes (Attio, HubSpot sensitive properties)? Report each one
   that is missing.
7. Are the scopes app-configured (Intercom, Attio)? Then the URL tells you nothing. Introspect the
   token (Attio) or probe (Intercom) before calling it a gap.
8. Was the scope string invalid (Zendesk)? A token is still issued, but every call returns 403.
   Report it as invalid, not missing.
