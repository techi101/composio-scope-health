# Google provider rules (scope-gap scanner)

Checked 29 Nov 2026. Primary sources only. "Disc" = Google API Discovery
document (`https://www.googleapis.com/discovery/v1/apis/<api>/<ver>/rest`, or
`https://<api>.googleapis.com/$discovery/rest?version=<ver>` for newer APIs).
Each method's `scopes` array in Disc is the same list shown in the method page's
"Authorization scopes" section ("Requires one of the following OAuth scopes").
Spot-checked: Gmail `users.messages.send` and Sheets `spreadsheets.values.get`
reference pages match Disc exactly.

## 0. Core rule (use this, not a hand-written hierarchy)

A method's scope list is an **OR** list. A grant satisfies method M if
`granted ∩ M.scopes ≠ ∅`. Google publishes no general "scope A implies scope B"
table. Derive implication from Disc instead:

> A **covers** B (inside one API) if every method that accepts B also accepts A.

The tables in section 1 were computed this way from Disc on 29 Nov 2026
(script logic: walk `resources.*.methods.*.scopes`). Re-run per scan. Disc can
change without notice.

## 1. Scope implication rules (computed from Disc, 29 Nov 2026)

### Gmail (`gmail/v1`, 79 methods). Classes from [Gmail scopes page](https://developers.google.com/workspace/gmail/api/auth/scopes)

| Grant | Accepted by | Covers (every method of) | Does NOT cover |
|---|---|---|---|
| `https://mail.google.com/` (R) | 53 methods | readonly, modify, compose, send, send.self, insert, labels, metadata, drafts*, messages*, settings.filters.readonly | **All 26 settings write methods**: filters.create/delete, forwardingAddresses.*, delegates.*, sendAs create/update/patch/delete/verify, smimeInfo.*, cse.*, updateImap/Pop/Vacation/Language/AutoForwarding |
| `gmail.modify` (R) | 50 | readonly, compose, send, insert, labels, metadata, drafts*, messages.readonly/modify | `messages.delete`, `messages.batchDelete` (permanent delete), settings writes |
| `gmail.readonly` (R) | 32 | metadata, labels.readonly, drafts.readonly, messages.readonly, filters.readonly | any write |
| `gmail.compose` (R) | 8 | send, send.self, drafts, drafts.create, drafts.readonly | labels, reads of non-draft messages |
| `gmail.send` (S) | 1 (`messages.send`) | send.self | drafts (`drafts.send` does not accept gmail.send) |
| `gmail.labels` (NS) | 6 | labels.create, labels.readonly | message reads |
| `gmail.settings.basic` (R) | 37 | settings.filters, filters.readonly | forwarding/delegates/sendAs create (need `gmail.settings.sharing`) |
| `gmail.metadata` (R) | 10 | labels.readonly | message bodies; `q` search (see pitfalls) |

Sole-scope methods: `settings.forwardingAddresses.create`, `delegates.create`,
`sendAs.create`, `updateAutoForwarding` accept **only** `gmail.settings.sharing`
(R, admin/domain-wide-delegation only per the scopes page). `updateImap`,
`updatePop`, `updateVacation`, `updateLanguage` accept **only** `gmail.settings.basic`.

### Drive (`drive/v3`, 64). Classes from [Drive scopes page](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

| Grant | Class | Covers | Notes |
|---|---|---|---|
| `drive` | R | everything except `apps.list` | only scope for `drives.create/update/delete/hide/unhide`, `files.emptyTrash`, `teamdrives.*` |
| `drive.readonly` | R | metadata.readonly, meet.readonly | |
| `drive.file` | NS | appdata, metadata, metadata.readonly (per-method) | per-file only: files the user opened/picked or the app created |
| `drive.metadata` | R | metadata.readonly | no content download |
| `drive.apps.readonly` | S | (only scope for `apps.list`) | |

### Docs / Sheets / Slides / Forms (all accept Drive scopes too)

| API | Write method accepts | Read method accepts | Classes (source) |
|---|---|---|---|
| Docs `documents.batchUpdate/create` | `documents`, `drive`, `drive.file` | `get`: + `documents.readonly`, `drive.readonly` | documents S, documents.readonly S ([Docs scopes](https://developers.google.com/workspace/docs/api/auth)) |
| Sheets `values.update`, `spreadsheets.create` | `spreadsheets`, `drive`, `drive.file` | `values.get`: + `spreadsheets.readonly`, `drive.readonly` | spreadsheets S, .readonly S, drive R, drive.readonly R, drive.file NS ([Sheets scopes](https://developers.google.com/workspace/sheets/api/scopes)) |
| Slides `presentations.create` | `presentations`, `drive`, `drive.file` | + `presentations.readonly`, `drive.readonly` | presentations S ([Slides scopes](https://developers.google.com/workspace/slides/api/scopes)) |
| Forms `forms.create` | `forms.body`, `drive`, `drive.file` | `responses.list`: `forms.responses.readonly`, `drive`, `drive.file` | `forms.body` does NOT cover `responses.list` |

Rule: `drive` covers Docs/Sheets/Slides/Forms methods; `spreadsheets` does NOT
cover Drive methods (files.list, permissions.create, files.export).

### Calendar (`calendar/v3`, 38). [Calendar scopes](https://developers.google.com/workspace/calendar/api/auth)

| Grant | Covers |
|---|---|
| `calendar` | all 17 other calendar.* scopes (all 38 methods) |
| `calendar.readonly` | calendarlist.readonly, calendars.readonly, events.readonly, events.owned.readonly, freebusy, settings.readonly |
| `calendar.events` | events.readonly. NOT calendars.insert, acl.insert, calendarList.* |
| `calendar.events.owned` | calendar.events (on Disc lists), events.readonly |
| `calendar.acls` | acls.readonly. `acl.insert` accepts only `calendar` or `calendar.acls` |

### Others

| API | Covers (Disc) | Sole-scope methods |
|---|---|---|
| Tasks | `tasks` ⊇ `tasks.readonly` | every write (`tasks.insert/patch/delete/move/clear`, `tasklists.insert/...`) = `tasks` only |
| People/Contacts | `contacts` ⊇ `contacts.readonly` | createContact/update/delete, contactGroups.* = `contacts` only; `otherContacts.list/search` = `contacts.other.readonly` only; `searchDirectoryPeople`, `listDirectoryPeople` = `directory.readonly` only. `contacts` does NOT cover otherContacts or directory |
| Meet v2 | `meetings.space.created` ⊇ readonly, settings | `spaces.create`, members.* = `meetings.space.created` only |
| YouTube v3 | `youtube.force-ssl` ⊇ youtube, youtube.upload, youtubepartner | `commentThreads.insert` = `youtube.force-ssl` only; `youtube.readonly` covers no write |
| Analytics Data v1beta | `analytics` ≡ `analytics.readonly` on all 11 methods | none |
| Search Console v1 | `webmasters` ⊇ `webmasters.readonly` | `sitemaps.submit/delete`, `sites.add/delete` = `webmasters` only |
| BigQuery v2 | `bigquery` ≡ `cloud-platform` (all 47) | `jobs.query` also accepts `cloud-platform.read-only` |
| Classroom v1 | `courses` ⊇ `courses.readonly`; `rosters` ⊇ rosters.readonly, profile.emails/photos | `courses.courseWork.create` = `classroom.coursework.students` only |
| Google Ads | single scope `adwords` (Disc `googleads/v22`) | developer token also required (not an OAuth scope) |
| Photos Library | see pitfall P6 | `albums.share` = `photoslibrary.sharing` only (scope now removed) |

## 2. Scope classes, verification, CASA

| Class | Verification | Security assessment (CASA) | Source |
|---|---|---|---|
| Non-sensitive | basic (brand) verification | no | [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes), [13464321](https://support.google.com/cloud/answer/13464321) |
| Sensitive | sensitive-scope verification: demo video, narrowest-scope justification, Limited Use | no | [13464321](https://support.google.com/cloud/answer/13464321) |
| Restricted | restricted-scope verification + annual re-verification | **yes, annual**, CASA tier AL1/AL2 via App Defense Alliance; required "if you store restricted scope data on servers (or transmit)" | [13465431](https://support.google.com/cloud/answer/13465431), [13463073](https://support.google.com/cloud/answer/13463073), Gmail/Drive scopes pages |

Re-review triggers (flag these):
- Adding any sensitive/restricted scope: "if your app starts to use the new
  sensitive or restricted scopes before they are approved, users will experience
  the unverified app screen and the app will be subject to the 100-user cap"
  ([FAQ 13463817](https://support.google.com/cloud/answer/13463817)). Cap is per project lifetime, cannot be reset.
- "The consent screen must also show the same exact scopes you are requesting"
  at re-verification ([13464321](https://support.google.com/cloud/answer/13464321)).
- New restricted scope beyond the assessed set: FAQ says no extra assessment
  only "if your app has been using the same set of restricted scopes" (13463817). Treat a new restricted scope as triggering one.

Not subject to verification ([13464323](https://support.google.com/cloud/answer/13464323)): Personal mode (creator only),
limited audience under 100 users (click-through warning), dev/testing projects
(100-user cap still applies), Internal (Workspace org-owned, internal user type).
A managed multi-tenant app like Composio's is none of these.

Known classes (verified on the cited pages):
- **Restricted**: `mail.google.com/`, gmail.readonly, compose, insert, modify, metadata, settings.basic, settings.sharing; drive, drive.readonly, drive.metadata(.readonly), drive.activity(.readonly), drive.meet.readonly, drive.scripts.
- **Sensitive**: gmail.send, gmail.addons.current.message.metadata/readonly; drive.apps.readonly; documents(.readonly), spreadsheets(.readonly), presentations(.readonly).
- **Non-sensitive**: gmail.labels, gmail.addons.current.action.compose, gmail.addons.current.message.action; drive.file, drive.appdata, drive.install.
- **Not classed on the API page** (Calendar, Tasks, People, YouTube, Analytics,
  Search Console, BigQuery, Ads, Classroom, Meet, Forms, and the new granular
  Gmail scopes in P2): the Cloud Console labels class automatically when the
  scope is added ([13463073](https://support.google.com/cloud/answer/13463073)). Scanner must mark these `class=unknown` and not guess.

## 3. Finding the scope a method needs: worked examples (Disc, 29 Nov 2026)

Method page: `developers.google.com/.../reference/rest/<ver>/<resource>/<method>`,
section "Authorization scopes". Machine route: Disc `methods.<m>.scopes`.

| # | Method (Disc id) | Accepts any one of | Minimal non-restricted grant |
|---|---|---|---|
| 1 | `gmail.users.messages.send` | mail.google.com, modify, compose, send, send.self, addons.current.action.compose | `gmail.send` (S) |
| 2 | `gmail.users.messages.delete` / `batchDelete` | mail.google.com, gmail.messages, gmail.messages.delete | none documented; `mail.google.com/` (R) |
| 3 | `gmail.users.messages.trash` | mail.google.com, messages, messages.delete, modify | none (all R or unclassed) |
| 4 | `gmail.users.settings.filters.create` | settings.basic, settings.filters | `mail.google.com/` does NOT work |
| 5 | `gmail.users.settings.forwardingAddresses.create` | settings.sharing only | admin/DWD only |
| 6 | `gmail.users.drafts.create` | mail.google.com, addons.current.action.compose, compose, drafts, drafts.create, modify | `gmail.send` does NOT work |
| 7 | `calendar.events.insert` | calendar, app.created, events, events.owned | `calendar.events` |
| 8 | `calendar.acl.insert` | calendar, calendar.acls | `calendar.events` does NOT work |
| 9 | `drive.files.list` | drive, appdata, file, meet.readonly, metadata, metadata.readonly, photos.readonly, readonly | `drive.file` (only app-visible files) |
| 10 | `drive.permissions.create` | drive, drive.file | `drive.file` |
| 11 | `drive.files.emptyTrash` | drive only | none |
| 12 | `sheets.spreadsheets.values.get` | drive, drive.readonly, drive.file, spreadsheets, spreadsheets.readonly | `spreadsheets.readonly` (S) |
| 13 | `docs.documents.batchUpdate` | documents, drive, drive.file | `documents` (S) |
| 14 | `tasks.tasks.insert` | tasks only | `tasks` |
| 15 | `people.otherContacts.list` | contacts.other.readonly only | `contacts` does NOT work |
| 16 | `youtube.commentThreads.insert` | youtube.force-ssl only | `youtube` does NOT work |
| 17 | `webmasters.sitemaps.submit` | webmasters only | |
| 18 | `meet.spaces.create` | meetings.space.created only | |
| 19 | `bigquery.jobs.query` | bigquery, cloud-platform, cloud-platform.read-only | |
| 20 | `forms.forms.responses.list` | drive, drive.file, forms.responses.readonly | `forms.body` does NOT work |
| 21 | `classroom.courses.courseWork.create` | classroom.coursework.students only | |

Gap test for a toolkit: for each tool, map its HTTP call to a Disc method id,
then `gap = (granted ∩ M.scopes == ∅)`. Report "needs any of M.scopes", and the
least-privileged member by class (NS < S < R; unknown last).

## 4. False-positive pitfalls

| # | Pitfall | Handling |
|---|---|---|
| P1 | String-prefix logic (`gmail.modify` "contains" `gmail.readonly`) is wrong in general. `mail.google.com/` fails all 26 Gmail settings-write methods | Use only Disc OR-lists |
| P2 | Disc lists newer granular Gmail scopes (`gmail.messages`, `.messages.readonly/.modify/.delete`, `gmail.drafts`, `.drafts.create/.readonly`, `labels.create/.readonly`, `settings.filters(.readonly)`, `send.self`) not on the Gmail scopes page (updated 10 Sep 2026) | Accept them as valid grants; class=unknown |
| P3 | `drive.file` appears in almost every Drive/Docs/Sheets/Slides/Forms method, but works only on files the app created or the user picked | Do not count `drive.file` as satisfying "list/read arbitrary user file" tools; flag "conditional" |
| P4 | Scope accepted but feature still fails: e.g. Gmail `messages.list` `q` param is not supported under `gmail.metadata` (known Gmail behavior, verify on the method page before reporting); Ads needs a developer token; settings.sharing needs domain-wide delegation | Mark "scope ok, other prerequisite" not "scope gap" |
| P5 | Equivalence pairs from Disc (`analytics` ≡ `analytics.readonly`, `bigquery` ≡ `cloud-platform`, `spreadsheets` ↔ `drive.file` on Sheets) mean list equality, not equal power | Never infer write rights from a readonly scope because lists match |
| P6 | Photos Library: `photoslibrary`, `photoslibrary.readonly`, `photoslibrary.sharing` removed 31 Mar 2025 ([Photos updates](https://developers.google.com/photos/support/updates)) but Disc still lists them | A tool needing them is broken by deprecation, not a scope gap |
| P7 | Some toolkits call two APIs (e.g. Sheets tool that also lists files via Drive `files.list`) | Map every HTTP call, not just the toolkit's headline API |
| P8 | Granted scope string normalisation: `email`/`profile`/`openid` aliases vs `userinfo.email`; trailing slash in `https://mail.google.com/` | Normalise before comparing |
| P9 | Disc and docs drift; Disc is regenerated by Google | Store Disc `revision` with every scan result |
| P10 | Managed app may hold more scopes than the toolkit's default request (incremental auth); compare against the scopes actually returned on the token, not the config | Read `scope` from the token response / tokeninfo |
