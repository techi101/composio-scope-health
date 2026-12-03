# Long-tail managed toolkits: scope rules (29 Nov 2026)

Scope: the 67 Composio-managed OAuth toolkits not covered by the Microsoft, Google, Slack, GitHub/Atlassian, CRM and Notion-etc helpers (see `MANAGED_LIST.md`).

**Default scopes** = the `scopes` default in each toolkit's `authConfigDetails` in `raw/toolkits_public_29nov.json`. This is what the auth-config form pre-fills. It is a proxy for what the managed app requests, not proof of it. Confirm with a live consent URL before you claim a gap.

**Evidence tags**
- **[V]**: provider doc fetched this session (29 Nov) and saved under `raw/docs_other/`. The scope names were checked in that copy.
- **[K]**: URL and rule come from prior knowledge. They were not fetched this session, so verify them before citing.
- **NO-EP**: the provider does not publish scopes per endpoint. Either it has no scopes, the scopes are coarse, or the mapping exists only in prose.

## Global false-positive rules
1. **Empty default ≠ no scopes.** These 12 toolkits have an empty default: cal, mailchimp, monday, timely, ynab, twitch, basecamp, freeagent, splitwise, ticketmaster, tiktok_ads, zeplin. Some providers have no scopes at all. Others take their scopes from the provider-side app config. For those, the managed app's real grant cannot be seen in this JSON.
2. **Tools that use API keys or the public API** are not OAuth gaps. Examples: Yandex geocoder and routes, Contentful CDA, Ticketmaster Discovery, and public Stack Exchange reads.
3. **Account role and plan limits** are not scope gaps. Examples: Canva brand templates and autofill (Enterprise), Blackbaud environment roles, FreeAgent user permission level, and Meta app review/advanced access.
4. **Implication.** Count a scope as covered when a granted scope implies it. The implication rules are listed per provider below.

## Strongest gap candidates (default scopes vs tool list in the same JSON)
| Toolkit | Default lacks | Tools that likely need it | Evidence |
|---|---|---|---|
| todoist | `data:delete`, `project:delete` (`data:read_write` = data:read + task:add only) | DELETE_TASK, DELETE_PROJECT2, DELETE_COMMENT, DELETE_LABEL_V1, DELETE_SECTION2 | [V] developer.todoist.com/guides |
| quickbooks | `com.intuit.quickbooks.payment` | CAPTURE_CHARGE, CREATE/DELETE_BANK_ACCOUNT, CREATE_ECHECK_PAYMENT (Payments API) | [V] scopes page |
| moneybird | `documents`, `bank`, `settings`, `estimates`, `time_entries` (default = sales_invoices only) | LIST_PURCHASE_INVOICES, *_DOCUMENT*, LIST_FINANCIAL_ACCOUNTS, LIST_LEDGER_ACCOUNTS, LIST_TAX_RATES | [V] auth page. Contacts work with any of 5 scopes, so contact tools are NOT gaps |
| sentry | `org:admin`, `project:admin`, `member:admin`, `team:admin`, `event:admin`, `alerts:*` | DELETE_PROJECT_BY_ID, DELETE_ORGANIZATION_MEMBER, DELETE_TEAM_*, alert-rule create/delete, DELETE_PROJECT_ISSUES | [V] permissions page + per-endpoint scopes on docs.sentry.io/api |
| exist | every `*_read` and `*_write` group except activity_read | GET_ATTRIBUTES_WITH_VALUES (other groups), ACQUIRE_ATTRIBUTE_OWNERSHIP, INCREMENT_ATTRIBUTE_VALUES | [V] developer.exist.io/reference/authentication/oauth2/ |
| wakatime | `read_stats`, `read_goals`, `read_orgs`, `email` | GET_USER_STATS, GET_USER_STATS_BY_RANGE, GET_INSIGHTS, GET_GOALS | [V] wakatime.com/developers |
| hugging_face | `read-repos`, `write-repos`, `manage-repos`, `inference-api`, `read-billing` (default = openid profile email) | CREATE_REPO, CREATE_*_COMMIT, branch/tag/secret tools, GENERATE_CHAT_COMPLETION, GET_SETTINGS_BILLING_* | [V] huggingface.co/docs/hub/oauth |
| crowdin | `tm`, `glossary`, `webhook`, `ai`, `report`, etc. (default = `project`) | *_GLOSSARY*, *_TMS*, ADD/DELETE_WEBHOOK, USERS_AI_* | [K] the scope page fetched but no tokens matched, so re-check |
| dub | `tags.*`, `domains.*`, workspace scopes (default = user.read, links.*) | CREATE/DELETE/UPDATE_TAG, CREATE/DELETE/UPDATE_DOMAIN, UPDATE_WORKSPACE | [V] dub.co/docs/integrations/quickstart |
| metaads | `leads_retrieval`, `pages_*`, `catalog_management` | LIST_LEADS, CREATE_LEAD_FORM, *_PAGES, *_CATALOG_* | [K] |
| boldsign | `BoldSign.Templates.All` and possibly others | template tools, if any are added (current tools are mostly documents) | [V] only Documents.All and Templates.All appear on the auth page |
| harvest | Default `harvest:read,harvest:write` matches **no** documented Harvest scope value | all | [V] the documented values are `harvest:{ID}`, `forecast:{ID}`, `harvest:all`, `forecast:all`, `all`. The scope comes from the app settings, so this is a config smell, not a proven gap |

## Per provider (alphabetical)

- **aircall**: one scope, `public_api`, which covers everything. No implication rules. NO-EP. developer.aircall.io/api-references [K]. Pitfall: an admin must install the app.
- **amazon**: Login with Amazon `profile`. The toolkit has 0 tools, so skip it. NO-EP. [K]
- **apaleo**: fine-grained `<area>.read`/`.manage`; `.manage` does not imply `.read` (check per endpoint). The Swagger UI lists required scopes per endpoint: api.apaleo.com/swagger [K]. The default list is long (46 scopes). Look for missing `webhooks`/`integration` scopes.
- **basecamp**: no scopes; the token has the user's full access. NO-EP. github.com/basecamp/bc3-api#authentication [K]
- **blackbaud**: SKY API scope is `full` only; access is set by the environment and the user's role. NO-EP. developer.blackbaud.com/skyapi/docs/authorization [K]. Pitfall: it also needs a `Bb-Api-Subscription-Key`.
- **boldsign**: `BoldSign.<Area>.All` scopes. developers.boldsign.com/authentication/oauth-2-0/ [V]. Per-area, not per-endpoint (NO-EP).
- **cal**: Cal.com API v2. OAuth clients carry permissions (e.g. EVENT_TYPE_READ, BOOKING_WRITE) that are set on the client, not in a scope parameter. Default is empty. NO-EP. cal.com/docs/api-reference/v2 [K]
- **canva**: `area:sub:read|write`; write does NOT imply read. Each Connect API endpoint lists its scopes: canva.dev/docs/connect/appendix/scopes/ [V]. Default lacks `design:permission:*` and `brandtemplate:*:write`. Pitfall: autofill and brand templates need Canva Enterprise (a plan limit, not a scope).
- **capsule_crm**: `read`, `write`. NO-EP. developer.capsulecrm.com/v2/overview/authentication [K]
- **contentful**: `content_management_read` ⊂ `content_management_manage`. Only the CMA uses OAuth. NO-EP. contentful.com/developers/docs/extensibility/oauth/ [K] (the fetch got HTTP 429). Pitfall: CDA/CPA tools use space API keys.
- **crowdin**: scopes per API area (`project`, `tm`, `glossary`, `webhook`, `ai`, `mt`, `report`, ...); some have `.read` variants, and the bare name implies `.read`. Each endpoint in the API reference shows its OAuth scope: developer.crowdin.com/api/v2/ [K]
- **dart**: `read`, `write`. NO-EP. [K]
- **daytona**: OIDC `openid profile email`; API access is governed by the token audience and org role. NO-EP. [K]
- **dialpad**: optional scopes (`calls:list`, `recordings_export`, `message_content_export`, `screen_pop`, `fax_message`, `change_log`, `offline_access`) on top of base access. Endpoints that need one say so in the API reference: developer.dialpad.com [K]. Pitfall: most endpoints need no scope.
- **dub**: `area.read`, `area.write`; write ⊇ read; `user.read` is always included. Scope table: dub.co/docs/integrations/quickstart [V]. Pitfall: OAuth apps installed before 13 Oct 2026 keep Partners access without new scopes.
- **eventbrite**: Eventbrite OAuth has no scope parameter; the token has the user's full access. The default scope list is probably ignored. NO-EP. eventbrite.com/platform/api#/introduction/authentication [K]
- **exist**: one `<group>_read` and one `<group>_write` per attribute group (activity, productivity, mood, sleep, workouts, events, finance, food, health, location, media, social, weather, symptoms, medication, custom, manual). Write ⊇ read is not stated. The mapping is per attribute group, not per endpoint. developer.exist.io/reference/authentication/oauth2/ [V]
- **facebook**: Graph permissions (`pages_*`, `read_insights`, ...). Each Graph API reference node lists its permissions: developers.facebook.com/docs/graph-api/reference [K]. Pitfalls: page endpoints need a Page access token; `pages_read_engagement` is a prerequisite; `manage_pages` and `publish_pages` are deprecated; Advanced Access needs app review.
- **fathom**: `public_api` only. NO-EP. [K]
- **freeagent**: no scopes; the user's FreeAgent permission level decides access. NO-EP. dev.freeagent.com/docs/oauth [K]
- **freshbooks**: `user:<resource>:read|write` scopes, defined on the app. Scope list at freshbooks.com/api/authentication [K] (the page is JS-rendered, so the tokens could not be checked). Default has 3 read scopes. LIST_JOURNAL_ENTRIES2 and the webhook tools are likely gaps.
- **gong**: `api:<area>:<verb>` scopes. The API docs that list the scope per endpoint are behind a Gong login (gong.app.gong.io/settings/api/documentation) [K]. Default list has 41 scopes.
- **gorgias**: `<area>:read|write`; write does not imply read. Scope list: developers.gorgias.com/docs/oauth2-scopes [K]. Default covers most areas; `statistics:write` does not exist.
- **greenhouse**: Harvest v3 `harvest:<resource>:<list|create|update|delete>`. Each endpoint in the v3 reference lists its scope: harvestdocs.greenhouse.io [K] (the /docs/oauth path returned 404). Default has no `:delete` scopes. Pitfall: v1/v2 tools use a Basic API key.
- **gumroad**: `view_profile`, `edit_products`, `view_sales`, `mark_sales_as_shipped`, `refund_sales` (also `view_payouts` [K]). Scope list: app.gumroad.com/api#api-scopes [K] (JS-rendered). The current 13 tools do not include refunds or payouts, so there is no gap.
- **harvest**: the scope is `harvest:{ID}|forecast:{ID}|harvest:all|forecast:all|all`, chosen by product/account in the app settings. NO-EP. help.getharvest.com/api-v2/authentication-api/authentication/authentication/ [V]. See the config smell in the table above.
- **instagram**: Instagram API with Instagram Login uses `instagram_business_*`. Each reference node lists its permissions: developers.facebook.com/docs/instagram-platform/reference [K]. Pitfall: the old `instagram_basic` and `instagram_manage_*` (Facebook Login path) are a different family; the old business_* scope names were deprecated in Jan 2025.
- **kit**: one scope, `public`. NO-EP. developers.kit.com [K]
- **linkhut**: `posts:read|write`, `tags:read|write`. NO-EP; the docs are thin [K].
- **mailchimp**: no scopes; the token has the user's full access. NO-EP. mailchimp.com/developer/marketing/guides/access-user-data-oauth-2/ [K]
- **metaads**: `ads_read` ⊂ `ads_management`; `business_management`. Permissions per node in the Marketing API reference: developers.facebook.com/docs/marketing-api [K]. Leads, pages and catalogs need extra permissions. Pitfall: app review.
- **monday**: `area:read|write` (boards, docs, workspaces, users, updates, webhooks, ...). Scopes are set in the app's OAuth settings; the default is empty. The API reference shows the required scope per object: developer.monday.com/api-reference [K]. developer.monday.com/apps/docs/oauth [V]
- **moneybird**: area scopes `sales_invoices, documents, estimates, bank, time_entries, settings`; with no scope parameter, `sales_invoices` is used. Contacts are allowed with any of 5 of them. Per-endpoint scope appears in the API docs: developer.moneybird.com [V auth page]
- **mural**: `area:read|write`; write does not imply read. Scope list: developers.mural.co/public/docs/scopes [V]. Per-endpoint "Required scopes" appear in the API reference [K].
- **omnisend**: `area.read|write`. NO-EP [K]. Default has no `campaigns.write` or `automations.write`.
- **pagerduty**: Scoped OAuth uses `<resource>.read|write`; `.write` ⊇ `.read`. Legacy apps use `read`/`write`. The REST reference shows "Scoped OAuth requires: ..." per endpoint: developer.pagerduty.com/api-reference [V oauth-functionality page]. Default `read,write` is the legacy model and covers all endpoints if accepted. Pitfall: mixing legacy and scoped models.
- **pinterest**: `area:read|write(_secret)`; write does not imply read; `_secret` is needed for secret boards. API v5 lists scopes per endpoint: developers.pinterest.com/docs/api/v5/ [K]. Scope list: developers.pinterest.com/docs/getting-started/scopes/ [V]. Default lacks `ads:*` and `catalogs:*`.
- **pinterest_ads**: same model as pinterest. Default `ads:read,ads:write,user_accounts:read`; lacks `catalogs:*` and `boards:read`.
- **prisma**: `workspace:admin` (covers all) plus `offline_access`. NO-EP [K].
- **pushbullet**: `everything` only. NO-EP. docs.pushbullet.com [K]
- **quickbooks**: product scopes `com.intuit.quickbooks.accounting` and `.payment` (plus payroll and others on partner programs); there is no implication between them. NO-EP within a product. developer.intuit.com/app/developer/qbo/docs/learn/scopes [V]
- **resend**: `full_access`, `sending_access` (mirrors API-key permissions). NO-EP [K].
- **roam**: `area:read|write` (groups, chat, recordings, transcript, admin:compliance). developer.ro.am [K]
- **servicem8**: `read_X` / `manage_X` / `publish_X`; manage ⊇ read [K]. Each REST endpoint lists its scope: developer.servicem8.com [K]
- **shippo**: `*` only. NO-EP [K].
- **splitwise**: no scopes. NO-EP. dev.splitwise.com [K]
- **square**: `RESOURCE_READ|WRITE`; WRITE does NOT imply READ. Each API reference endpoint lists its permissions; the full mapping is at developer.squareup.com/docs/oauth-api/square-permissions [V]. Default lacks `BANK_ACCOUNTS_READ`, `PAYOUTS_READ`, `TIMECARDS_*`, `CASH_DRAWER_READ`, `LOYALTY_WRITE`, `VENDOR_*`, `ONLINE_STORE_*`, but the current tools barely touch those areas.
- **stack_exchange**: `read_inbox`, `no_expiry`, `write_access`, `private_info`; each method doc says which one it needs. api.stackexchange.com/docs/authentication [V]. All current tools are reads, so there is no gap.
- **stripe**: Connect OAuth `read_only` ⊂ `read_write`. NO-EP; restricted-key permissions are a separate system. docs.stripe.com/connect/oauth-reference [K]
- **supabase**: Management API scopes `<area>:read|write` (projects, database, secrets, auth, ...); the legacy `all` covers everything. The Management API reference shows the scope per endpoint: supabase.com/docs/reference/api [K] (the fetched scope page had no tokens). Default `all`, so no gap unless `all` is retired.
- **ticketmaster**: Discovery and most reads use an API key; Partner/OAuth use is limited. Default is empty. NO-EP [K].
- **ticktick**: `tasks:read`, `tasks:write`. NO-EP. developer.ticktick.com [K]
- **tiktok_ads**: permissions are granted on the developer app (scope groups), with no scope parameter. Per-endpoint permission groups appear in business-api.tiktok.com docs [K]. Default is empty, so the real grant is invisible here.
- **timely**: no scopes. NO-EP. dev.timelyapp.com [K]
- **twitch**: fine-grained `area:verb:object`; `manage` does not imply `read`. Each Helix endpoint states "requires a user access token that includes the X scope": dev.twitch.tv/docs/api/reference [K]; dev.twitch.tv/docs/authentication/scopes/ [V]. Default is EMPTY even though the toolkit has 131 tools. This is a high-priority check: the managed app may request scopes on its side.
- **typeform**: `area:read|write` plus `offline`; write does not imply read. Scope-to-endpoint table: typeform.com/developers/get-started/scopes/ [V]. Default covers every area the current tools use.
- **webex**: `spark:all` covers most user-level `spark:*`. It does not cover `meeting:*`, `spark-admin:*`, or other product families. Each reference endpoint lists its scopes: developer.webex.com/docs/integrations [V]. The current 26 tools have no meeting or admin names, so there is likely no gap.
- **wakatime**: `read_summaries[.x]`, `read_stats[.x]`, `read_goals`, `read_orgs`, `write_orgs`, `read_private_leaderboards`, `write_private_leaderboards`, `read_heartbeats`, `write_heartbeats`, `email`. The parent scope ⊇ its `.x` sub-scopes. Each endpoint names its scope: wakatime.com/developers [V]
- **wrike**: `Default` (legacy full access), `wsReadOnly` ⊂ `wsReadWrite`, plus `amRead*`/`amReadWrite*` admin scopes. Each method page lists its accepted scopes: developers.wrike.com [K]. Default includes all of these.
- **whatsapp**: `whatsapp_business_management`, `whatsapp_business_messaging`, `business_management`. Each Cloud API reference endpoint lists its permissions: developers.facebook.com/docs/whatsapp/cloud-api/reference [K]. Pitfall: system-user tokens and app review.
- **yandex**: Yandex ID scopes per service (`login:*`, `cloud_api:disk.*`, `metrika:*`, ...). Default is only `login:*`. Current tools target Disk, Music, Metrika, Maps and Cloud. Maps (geocoder, routes, tiles, search) use API keys, so they are not gaps. Disk, Metrika and Music via OAuth are likely gaps. NO-EP: the scopes are chosen per app in oauth.yandex.ru. yandex.ru/dev/id/doc [K]
- **ynab**: optional `read-only`; no scope means full access. NO-EP. api.ynab.com [K]
- **zeplin**: no scopes. NO-EP. docs.zeplin.dev [K]

**Providers with NO-EP (no published per-endpoint scope list):** aircall, amazon, basecamp, blackbaud, boldsign, cal, capsule_crm, contentful, dart, daytona, eventbrite, exist (per attribute group), fathom, freeagent, harvest, kit, linkhut, mailchimp, omnisend, prisma, pushbullet, quickbooks (per product), resend, shippo, splitwise, stripe, ticketmaster, ticktick, timely, yandex, ynab, zeplin. Gong publishes a per-endpoint list, but only behind a login.
