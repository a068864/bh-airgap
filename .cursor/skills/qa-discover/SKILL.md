---
name: qa-discover
description: >-
  Complete incomplete manual QA cases by discovering the live page with
  bh-airgap, filling only non-secret test data, and writing findings markdown.
  Use when the user has a normalized test inventory that lacks URLs, steps,
  locators, data, or expected results. Do not invent specifics. Do not rewrite
  Gherkin or WebDriver suites as harness snippets.
---

# QA discover (draft)

**Status:** draft. Follow this skill when the job is “these tests are listed but thin.” Prefer an empty `unknown` over a plausible guess.

This skill is the *work method*. Browser primitives live in repo-root `SKILL.md` (bh-airgap). If a rule here conflicts with bh-airgap safety rules (SSO, passwords, loopback CDP), bh-airgap wins.

To have the agent **learn on every hop** (nav graph + screen catalog, reuse next visit): paste `.cursor/skills/qa-discover/PROMPT-learn-navigate.md`.

## Job

For each sparse case: find the screen, observe the UI, optionally walk a safe fill, and write what you learned as markdown. The inventory keeps stable ids and titles. Findings files hold the missing specifics.

Done means: every in-scope case has a findings file, `_index.md` is current, and nothing in those files is presented as fact unless it was **observed** on the live page this run (or copied unchanged from the inventory).

## Do not

- Invent a start URL, menu path, locator, test datum, or expected result
- Type passwords, OTP, PIN, recovery codes, or SSO fields. Empty dedicated profile: **stop at a login wall and ask**
- Use the managed work browser or a non-loopback `BU_CDP_URL`
- Submit in production. In UAT, do not click the final Confirm/Submit/Approve/Release unless the case explicitly requires a posted transaction **and** the user said UAT is in play
- Rewrite an existing Gherkin/WebDriver/Playwright suite as `bh.cmd -c` snippets
- Crawl the whole bank app “to be thorough”
- Parse `data/tmp/page.html` for XPaths — live DOM / AX tree only
- Commit secrets, session tokens, customer PII, or screenshots of real customer records
- Point CDP at Citrix/RDP. The harness only sees a local Chromium tab

## Inputs

Use the inventory the user named. If they only said “the list,” look in this order and stop at the first real file:

1. Path they pasted or `@`-mentioned
2. `qa/inventory.md`, `qa/inventory.csv`, `qa/inventory.json`
3. `tests/normalized.md`, `tests/inventory.csv`

Do not require a rigid schema. Normalize in memory to these fields (missing is normal):

| Field | Meaning |
| --- | --- |
| `id` | Stable case id. Required. If the list has none, assign `TMP-###` and record that you invented only the id |
| `title` | Short name. Required |
| `app` | Application or channel (e.g. internet banking, payments hub) |
| `module` | Area / menu (e.g. FX, standing orders) |
| `role` | Maker / checker / viewer / ops, if stated |
| `env` | UAT / SIT / pre-prod. If missing, assume **not prod** and still refuse prod hosts |
| `start_url` | Often empty |
| `preconditions` | Data, entitlements, prior cases |
| `steps` | Often empty or one-liners |
| `test_data` | Often empty. Never treat a password in the list as something to type until the user confirms a test account |
| `expected` | Often empty |
| `notes` | Free text, known gaps |

If the file is a markdown table, CSV, or JSON list, map columns by header (case-insensitive, ignore punctuation). Extra columns stay in `notes`.

Work a subset when the user names ids, an app, or a priority. Otherwise work **blocked-on-missing-specifics first** (no URL, no steps), then the rest. Cap a run to what you can evidence; do not half-write 200 files.

## Outputs

Write next to the inventory by default:

```
qa/findings/_index.md
qa/findings/<app-slug>/<id>.md
qa/questions.md
```

`<app-slug>` is lowercase, hyphenated `app` (or `_unsorted`). If the inventory is outside the repo or the user wants local-only notes (typical on a bank workstation):

`$BH_AGENT_WORKSPACE/findings/` (same filenames). Say which root you used in `_index.md`.

Do **not** put findings inside gitignored `data/` unless the user asked for local-only.

Screenshots and raw AX dumps: `$BH_AGENT_WORKSPACE/tmp/<id>/` (not the findings markdown tree). Link the path from the findings file. Redact customer names/account numbers in any screenshot you *do* keep.

Optional, only after a page was actually opened and `BH_DOMAIN_SKILLS=1`: durable host notes in `$BH_AGENT_WORKSPACE/domain-skills/<host>/`. Those notes describe the **screen**, not a single case. Keep them generic (labels, not customer values).

Reusable locators that survived a real walk: `$BH_AGENT_WORKSPACE/agent_helpers.py`. Name functions after the screen, not the case id.

**Default: do not edit the inventory.** Findings are the fill-in. Update the inventory only if the user asked, and then only `observed` fields.

## Evidence grades

Every added specific gets one grade. Use these words in findings files.

| Grade | Meaning | Allowed in inventory update? |
| --- | --- | --- |
| `observed` | Seen on the live page (or a screenshot you took) this run | Yes, if user asked to patch the list |
| `from-inventory` | Copied from the normalized list, not re-checked | Leave as-is |
| `inferred` | Reasonable (disabled menu, sibling screen, stale wiki). Say why | No |
| `unknown` | Looked, not found | No — add a question instead |

Never upgrade `inferred` to `observed` without another look at the live page.

## Case status (for `_index.md`)

| Status | Meaning |
| --- | --- |
| `listed` | Inventory row only; not opened |
| `not-found` | Could not resolve a screen. Questions filed |
| `blocked` | Login, entitlement, environment, dual-control, CDP policy |
| `documented` | Page opened; fields/labels recorded; no fill |
| `walked` | Navigated the happy path without a committing submit |
| `filled` | Non-secret fields populated; still no forbidden submit |
| `posted` | User-approved UAT submit actually happened (rare) |

## Per-case loop

1. Read the row. Copy `id` / `title` / `app` into a new findings file with status `listed`.
2. Resolve a URL or menu path (below). If none: status `not-found`, append `qa/questions.md`, stop the case.
3. `bh.cmd --airgap-check`. If CDP is down: `bh.cmd browser` and recheck. If still down, stop the **run** (policy / missing browser) — do not skip ahead inventing UI.
4. `new_tab(url)` then `wait_for_load()`. SPAs: `wait_for_element(...)` and/or `wait_for_network_idle()`. First navigation is `new_tab`, not `goto_url`.
5. If the tab is login / SSO / MFA: status `blocked`, ask, do not type secrets.
6. Dump the page (AX + form map + `page_info()`). Screenshot if layout matters.
7. Map inventory words (title, module, step fragments) onto visible headings, tabs, and labels. Record misses as `unknown`, not as “probably the other menu.”
8. Fill only when it helps document the case and the fill is safe (see Filling). Prefer `fill_input` on React/Vue fields.
9. Stop before committing actions unless posting was explicitly in scope.
10. Write the findings file. Update `_index.md`. Add questions for every `unknown` that blocks a human from running the case.

After harness code edits: `bh.cmd --reload` before the next snippet.

## Resolving a missing start URL

Try in order. Stop when you have an `observed` URL (address bar after the screen is showing) or you have failed.

1. Same inventory: another case in the same `app` / `module` with a URL. Open it and walk **visible** nav toward this case’s title. Record the hop as observed.
2. Existing findings / domain-skills for that host.
3. User-stated base (e.g. “payments UAT home”). Open that only.
4. In-app search or sitemap **on that host**.
5. If the user pasted a URL catalog or Confluence export in-repo, search it. Do not scrape the public internet for internal bank URLs (leaks names of internal systems).

Do not guess environments (`-uat` vs `-sit`) or hostnames. Wrong host is worse than `unknown`.

## Page dump (use this shape)

Filter AX in Python before printing — full trees are unreadable. Keep named controls:

```
bh.cmd -c "new_tab('URL'); wait_for_load(); print(page_info()); nodes=cdp('Accessibility.getFullAXTree')['nodes']; keep=[];
[keep.append({'role':(n.get('role') or {}).get('value'),'name':(n.get('name') or {}).get('value'),'id':n.get('backendDOMNodeId')}) for n in nodes if (n.get('name') or {}).get('value') and (n.get('role') or {}).get('value') in ('textbox','searchbox','combobox','button','link','heading','checkbox','radio','menuitem','tab','switch','listbox')];
print(keep)"
```

Form map from the live DOM (labels, not guessed CSS):

```
bh.cmd -c "print(js('''JSON.stringify([...document.querySelectorAll('input,select,textarea,button,[role=textbox],[role=button]')].map(e=>({tag:e.tagName,type:e.type,name:e.name,id:e.id,label:(e.labels&&e.labels[0]&&e.labels[0].innerText)||e.getAttribute('aria-label')||'',ph:e.placeholder||'',shown:!!(e.offsetWidth||e.offsetHeight)})).filter(x=>x.shown||x.label||x.name||x.id))'''))"
```

Click path: AX `backendDOMNodeId` → `DOM.getBoxModel` content quad center → scroll if off-viewport → `click_at_xy`. Confirm with `js(...)` or `page_info()`. AX miss → `js(...)`. Images/layout → `capture_screenshot()` (`full=True` beyond viewport). Live XPaths → `js()` + `document.evaluate`. Iframes: `iframe_target(url_substr)` then `js(..., target_id=...)`.

Stale / `about:blank` / `chrome://`: `ensure_real_tab()`. `new_tab()` / `switch_tab()` do not raise the tab; `activate_tab` only if the user asked or the page stalls while hidden.

cmd.exe has no heredocs. Always `bh.cmd -c`.

## Filling

Allowed without extra permission:

- Empty text/selects on a **search / filter / draft** screen in non-prod, using obviously fake values (`TESTID`, `1.00`, yesterday’s date)
- Values the inventory already listed as `test_data`, if they are not secrets

Ask first (and default to skip):

- Anything that creates, pays, books, releases, or approves
- Amounts, beneficiary accounts, rate tickets, customer search by real identifiers
- Checker / dual-control steps (stop after maker draft when in doubt)
- File upload of real documents

Never:

- Passwords / OTP / PIN
- Production
- “Just click Submit so we know it works”

Record what you typed (synthetic values) in the findings file. If you did not fill, say `fill: skipped` and why.

## Findings file template

One file per case. Use this outline; delete unused subheadings only if they truly do not apply.

```md
# {id} — {title}

- status: documented | walked | filled | blocked | not-found
- app / module / role / env:
- inventory source: {path} row/id
- last walked: {ISO date}
- start_url: {url or unknown} ({observed|inferred|unknown})
- url after walk: {address bar, observed}

## What the inventory already had

{verbatim gaps: missing URL, steps, data, expected}

## Screen

- heading / title:
- visible tabs / sections:
- screenshot: {path or none}

## Fields (observed)

| Label | Control | Locator (observed) | Required? | Notes |
| --- | --- | --- | --- | --- |

## Steps (observed)

1. ...
2. ...

## Data used

| Field | Value | Grade |
| --- | --- | --- |

## Expected result

- from-inventory: {or empty}
- observed this run: {or unknown}

## Gaps still blocking a human tester

- [ ] ...

## Blockers

- {login / entitlement / locator unstable / iframe / none}

## Evidence

- grade summary: what is observed vs inferred vs unknown
- helpers added: {agent_helpers.py symbols or none}
```

Locators: prefer accessible name + role, then a short CSS/XPath you **evaluated live**. One locator per field is enough. Do not dump three fragile alternatives “just in case.”

## `_index.md` template

```md
# QA findings index

Root: qa/findings/
Inventory: {path}
Harness: bh-airgap (loopback CDP)

| id | title | app | status | start_url | findings | open questions |
| --- | --- | --- | --- | --- | --- | --- |
```

Update the row every time you touch a case. Status in the index must match the case file.

## `qa/questions.md`

Append-only list for humans. Each item: `id`, one question, why it blocks, what you already tried. No placeholders like “TBD URL.”

## When the page is not a simple form

- **Wizard / SPA:** wait for the heading or primary button after each hop; one findings section per step.
- **Table / search then drill-in:** document search fields and the row action separately; do not use a row’s customer name as a locator.
- **Iframe / embedded channel:** record the iframe URL substring; interact inside it.
- **Print / PDF / download:** note the trigger; do not parse the PDF unless asked.
- **Only available to another role:** status `blocked`, question for a test user with that entitlement.

## Stop the case (not the whole run)

Login wall, missing entitlement, unknown URL after the resolution list, native dialog you cannot dismiss without guessing, destructive confirm, or the UI does not match the title at all (wrong app). Write `blocked` / `not-found` and move to the next id.

## Stop the whole run

CDP never comes up (`RemoteDebuggingAllowed=false` or no browser). You were asked to use prod. The user has not confirmed the environment. You would need secrets to continue.

## Quality bar

A findings file is ready for a tester when they can open the URL (or follow the observed menu path), see the named fields, and know what is still unknown. It is **not** ready if a URL or locator was inferred and not labeled, or if expected results were invented to look complete.

bh-airgap remains the way you click. This skill remains the way you write. Do not “helpfully” expand the official automation pack from these notes unless the user asks for that as a separate task.
