# data.json schema (v1)

`index.html` fetches `./data.json` and renders it. All text is inserted with
`textContent`; only `http`/`https` URLs become links. Missing optional
sections are skipped. See `sample_data.json` for a full fake example.

| Field | Type | Req | Notes |
|---|---|---|---|
| `sample` | bool | yes | `true` shows the yellow "SAMPLE DATA" banner. Real data: `false`. |
| `schema_version` | int | no | `1` |
| `generated_at` | string | yes | ISO date of the scan, shown in header |
| `title` | string | no | page `<h1>` and `<title>` |
| `summary.toolkits_scanned` | int | yes | |
| `summary.tools_scanned` | int | yes | |
| `summary.candidate_gaps` | int | yes | rows flagged by the static check |
| `summary.validation_sample_size` | int | yes | |
| `summary.confirmed_in_sample` | int | yes | |
| `summary.precision` | number 0..1 | yes | shown as % (null shows "–") |
| `summary.note` | string | no | small line under the numbers |
| `gaps[]` | array | yes | one row per toolkit |
| `gaps[].toolkit` | string | yes | display name |
| `gaps[].toolkit_slug` | string | no | Composio slug, searchable |
| `gaps[].toolkit_url` | url | no | Composio toolkit page |
| `gaps[].tools_affected` | int | yes | default sort key (desc) |
| `gaps[].tools` | string[] | no | tool slugs; first 4 shown, all searchable |
| `gaps[].scopes_to_add` | string[] | yes | missing scopes |
| `gaps[].status` | enum | yes | `confirmed` \| `candidate` \| `false_positive` |
| `gaps[].provider_doc_url` | url | yes | provider doc proving the scope need |
| `gaps[].provider_doc_label` | string | no | link text |
| `gaps[].rereview_risk.level` | enum | no | `high` \| `medium` \| `low` \| `none` (default `none`) |
| `gaps[].rereview_risk.note` | string | no | e.g. "Google restricted scope: CASA assessment" |
| `one_scope_fixes` | object | no | Fig. 2. `{toolkit, scope, tools: string[]}`; first 8 tools drawn, rest "+N more" |
| `worked_example` | object | no | trace card, fields below |
| `.toolkit`, `.tool`, `.tool_url` | string/url | | |
| `.endpoint` | object | | `{method, path, url}` |
| `.provider_doc` | object | | `{required_scopes: string[], url, label, quote}` |
| `.requested_scopes` | string[] | | what the managed app requests |
| `.requested_scopes_source` | url | | where that list was read |
| `.missing_scopes` | string[] | | |
| `.consequence`, `.note`, `.evidence_url` | string/url | | |
| `validation` | object | no | `{summary, method, sample_size, confirmed, false_positive, inconclusive, precision, items[]}` |
| `validation.items[]` | object | | `{toolkit, tool, result: confirmed\|false_positive\|inconclusive, note, evidence_url}` |
| `checked_fine[]` | object | no | `{toolkit, tools_scanned, note, url}` |
| `method[]`, `limits[]` | string[] | no | numbered / bulleted lists |
| `sources[]` | object | no | `{label, url}` in footer |
| `author` | object | no | `{name, role, links: [{label, url}]}` |
| `disclaimer` | string | no | footer; default says not affiliated with Composio |

Test locally: copy the data to `site_shell/data.json`, run
`python -m http.server` inside `site_shell`, open http://127.0.0.1:8000/.
