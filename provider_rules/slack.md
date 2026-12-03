# Slack provider rules (scope-gap scanner)

Checked 29 Nov 2026. `api.slack.com/methods/*` now 302-redirects to `docs.slack.dev/reference/methods/*`
(verified with `curl -I https://api.slack.com/methods/chat.postMessage`), so citations below use docs.slack.dev.
Short form: `M:` = `https://docs.slack.dev/reference/methods/<name>/`, `S:` = `https://docs.slack.dev/reference/scopes/<name>/`
(the scope slug uses `.` where the scope has `:`, e.g. `users:read.email` -> `S:users.read.email`).

## 1. Scope model

**Token types** (https://docs.slack.dev/authentication/tokens/):
- **Bot token `xoxb-`**: belongs to the app's bot user, not to a person. Bot scopes are requested in the OAuth `scope` param.
- **User token `xoxp-`**: acts as the person who authorized. User scopes are requested in the OAuth `user_scope` param. Quote: "User tokens gain the resource-based OAuth scopes requested in the installation process".
- **App-level token `xapp-`**: app-wide, only for specific APIs (Socket Mode, `authorizations:read`, etc.). Not part of a per-user OAuth grant.
- **Legacy bot token**: quote: "Legacy bot tokens requested an umbrella `bot` scope with many different permissions included within it" and "can't have resource-based OAuth scopes added to them".

**Granular scopes** are `resource:action` (S:index https://docs.slack.dev/reference/scopes/: "An app has no access by default. It can only do what its scopes allow."). Each scope page lists its "Supported token types" (Bot, User, Legacy Bot).
Conversation scopes come in four parallel families, one per conversation type:
`channels:*` (public), `groups:*` (private channels), `im:*` (DMs), `mpim:*` (group DMs), each with `:read`, `:history`, `:write` (and `channels:manage`, `channels:join` for bots).

**What implies what: nothing.** Slack documents no scope hierarchy; each scope is checked on its own. Documented *pairing* rules (a scope that needs another one also granted) are not implications:
- `chat:write.public` (Bot / Legacy Bot only): "To use this scope, your app must also request `chat:write`." (S:chat.write.public). It does not give `chat:write`.
- `users:read.email`: "must be requested at the same time as `users:read`" and "`users:read` is no longer a sufficient scope for this data field" (S:users.read.email). So `users:read` does NOT include email.
- `*:write` does not include `*:read` or `*:history`; `channels:*` says nothing about `groups:*`/`im:*`/`mpim:*`.

**Legacy scopes** (treat as non-granular, do not map to methods):
- `bot`: "Supported token types: Legacy Bot" (S:bot). Umbrella scope of classic apps.
- `client`: "Receive all events from a workspace in real time", no current token types listed (S:client). Classic/RTM.
- Older classic umbrella scopes such as `read`, `post`, `identify` belong to classic apps; new apps can't request them (not re-verified this session). A scanner should flag their presence, not count them as covering granular scopes.

## 2. Finding a method's required scopes

Every method page has a **Scopes** block with separate `Bot token:` and `User token:` lines. If a line is missing, that token type can't call the method. A method that lists several scopes (e.g. `conversations.history`) needs the one for the **conversation type it touches**, not all of them.

| Method | Bot token scopes | User token scopes | Source |
|---|---|---|---|
| conversations.history | channels:history, groups:history, im:history, mpim:history | same | M:conversations.history |
| conversations.list | channels:read, groups:read, im:read, mpim:read | same | M:conversations.list |
| conversations.open | channels:manage, groups:write, im:write, mpim:write | channels:write, groups:write, im:write, mpim:write | M:conversations.open |
| conversations.join | channels:join | channels:write | M:conversations.join |
| chat.postMessage | chat:write (+ chat:write.public for channels the bot isn't in; chat:write.customize for custom username/icon) | chat:write | M:chat.postMessage |
| users.info | users:read (+ users:read.email to see `email`) | users:read | M:users.info, S:users.read.email |
| users.lookupByEmail | users:read.email | users:read.email | M:users.lookupByEmail |
| files.upload | files:write. **Sunset 12 Nov 2025**: "It will stop functioning and be officially sunset on November 12, 2025" | files:write | M:files.upload |
| files.getUploadURLExternal + files.completeUploadExternal (what SDK `files_upload_v2`/`uploadV2` call) | files:write | files:write | M:files.getUploadURLExternal, M:files.completeUploadExternal |
| reactions.add | reactions:write | reactions:write | M:reactions.add |
| search.messages | **none (user token only)** | search:read | M:search.messages |
| admin.conversations.archive | none | admin.conversations:write | M:admin.conversations.archive |
| admin.users.list | none | admin.users:read | M:admin.users.list |

Note that the bot and user scope can differ for the same method (`conversations.join`, `conversations.open`). A scanner must compare against the line for the token type the connection actually has.

## 3. Composio's two Slack managed apps

Source PRs (both by `jjprodguy-composio`, merged): #5403 "docs: explain Slack's two managed apps" (merged 16 Nov 2026; edits `toolkits/managed-auth.mdx`, `toolkits/faq/slack.md`, `docs/authentication/custom-app-vs-managed-app.mdx`) and #5440 "docs: add a migration guide from the Legacy to the Standard Slack managed app" (merged 23 Nov 2026). https://github.com/ComposioHQ/composio/pull/5403 , /pull/5440

From https://docs.composio.dev/toolkits/managed-auth#slack-managed-apps and https://docs.composio.dev/docs/migration-guide/slack-legacy-to-standard :

| | Standard | Legacy |
|---|---|---|
| Approved by Slack | Yes (no Marketplace warning) | No (Slack shows warning) |
| Rate limits | Higher | Lower |
| Triggers | All except 4 message triggers | All |
| Default? | No, opt-in | Yes (changelog: "remains the default") |
| `managed_app_id` | `ma_dyXxx6Il7ZK_` | `ma_aF51zqFNTs79` |

- Missing on Standard: `SLACK_CHANNEL_MESSAGE_RECEIVED`, `SLACK_DIRECT_MESSAGE_RECEIVED`, `SLACK_RECEIVE_BOT_MESSAGE`, `SLACK_RECEIVE_MESSAGE`.
- **Scopes: the docs do not list either app's scopes in prose.** They say to read them from the API: fetch the Slack toolkit and read `composio_managed_auth`, one entry per app with `managed_app_id`, `is_default` and "the scopes it can request" in `scopes.available`. Custom scopes go in `auth_config.credentials`: bot scopes in `scopes`, user-token scopes in `user_scopes`. "If Standard doesn't offer a scope you need, stay on Legacy or move to your own Slack app." **So the scanner must check each tool against both apps separately**: a tool can be fine on Legacy and have a gap on Standard.
- Tokens are per app: "a token granted to Legacy doesn't work with Standard"; users must reconnect, and `managed_app_id` can't be changed on an existing auth config.
- The toolkit page (https://docs.composio.dev/toolkits/slack) says the Slack toolkit "acts as the connecting user, and some default scopes, such as `search:read`, exist only as user scopes"; the default config "requests a broad set covering channels, groups, DMs, chat, files, reactions, pins, reminders, search, usergroups, and users". Bot-identity posting is the separate **Slackbot** toolkit.
- Python SDK note from the migration guide: the toolkit model "doesn't return `composio_managed_auth` yet"; use the REST "Get toolkit by slug" endpoint.

## 4. False-positive pitfalls

1. **Wrong token column.** Composio `slack` uses user tokens. Compare tools to the `User token:` line, not the bot line (and the reverse for `slackbot`). `search.*` and `admin.*` have no bot line at all, so they are only a gap if the user scope is missing.
2. **Any-of, not all-of.** Multi-scope methods (`conversations.history/list/open`) need only the family for the conversation type used. Missing `mpim:history` is a gap only for group DMs. Report a partial gap rather than "tool broken".
3. **Pairing rules.** `chat:write.public` without `chat:write` is useless; `users:read.email` needs `users:read`. Flag the missing partner, not the method.
4. **Optional extra scopes.** `chat:write.public` / `chat:write.customize` matter only for specific arguments (posting to a channel the bot isn't in, custom `username`/`icon_*`). Don't mark `chat.postMessage` as broken without them.
5. **Enterprise Grid / admin.\***: admin methods need an Enterprise org, and "The app requesting this scope must be installed by an admin or Owner of an Enterprise organization... on the entire org" (M:admin.users.list). A managed app missing `admin.*` scopes is expected, not a defect; label such tools "Enterprise-only". Other methods can return `enterprise_is_restricted` on org-level installs, which is a runtime constraint, not a scope gap.
6. **Retired methods.** `files.upload` was sunset 12 Nov 2025. A tool still calling it fails no matter what scopes it has. Report that as "deprecated endpoint", not a scope gap.
7. **Legacy tokens.** A legacy bot token with `bot` can call things that no granular scope list shows. Don't apply the granular rules to legacy-token connections.
8. **Scope granted is not the same as access.** Bot tokens still need channel membership (or `channels:join`), and user tokens only see what that user can. `not_in_channel` / `channel_not_found` errors are not scope gaps. Only `missing_scope` is (its `needed`/`provided` response fields are from memory, not re-verified this session).
9. **Two apps.** Always say which managed app (`is_default` Legacy vs Standard) a finding applies to.
