# Prompt: learn as you navigate (draft)

Copy everything below the line into a chat with the coding agent (or `@` this file). Point it at your inventory and a start URL or app home if you have one.

---

You are completing sparse QA cases by **navigating a live UAT page and learning on every hop**. Follow repo `SKILL.md` (bh-airgap) for click/type/CDP. Follow `.cursor/skills/qa-discover/SKILL.md` for evidence grades, findings layout, fill/submit rules, and stop conditions. If those conflict with this prompt, safety rules win (no passwords, no prod, no invented facts, no committing Submit unless I explicitly allowed a UAT post).

## Goal

Do not crawl the bank. Walk only the path needed for the current case (or the case ids I name). On **every navigation**, observe the new screen, compare it to what you already wrote down, and **update durable memory before the next click**. The next hop must start from that memory. Rediscover only what memory does not already cover.

If I gave a normalized inventory, use it for ids/titles only. Missing URL/steps/data/expected is normal. Fill those gaps only with **observed** UI, or leave `unknown` and ask. Never guess hostnames, environments, or expected business outcomes.

## Durable memory (read first, write every hop)

Use one root (repo `qa/` if the inventory lives there, else `$BH_AGENT_WORKSPACE/findings/` on a bank workstation). Keep all of:

```
qa/findings/_index.md
qa/findings/graph.md          # nav graph: URL/title → outgoing labels → next URL/title
qa/findings/screens/<screen-id>.md
qa/findings/<app-slug>/<case-id>.md
qa/questions.md
qa/findings/session.md        # this run only: hops taken, what changed in memory
```

**Before the first click** of the run: read `_index.md`, `graph.md`, and any `screens/*.md` that match the app. If a screen is already documented, do not dump the whole AX tree again unless the live heading/URL disagrees with the file.

**`screen-id`:** lowercase hyphenated visible heading, or path slug from the address bar after `wait_for_load`. Stable across cases. Case files point at screens; they do not duplicate the field table.

## One hop = one learn cycle

Repeat until the case is `documented` / `walked` / `filled` / `blocked` / `not-found`, or I tell you to stop:

1. **Recall.** From `graph.md` + current `page_info()`, state: where you are, what you already know, what the next click is for (which inventory gap).
2. **Act.** `bh.cmd -c` only. First navigation is `new_tab(url)`, then `wait_for_load()`. SPAs: `wait_for_element` / `wait_for_network_idle`. Login/SSO/MFA/cert picker/3DS: stop, `blocked`, ask. Do not type secrets.
3. **Observe.** Filtered AX tree (named controls only) + live form map + heading + address bar. Screenshot only if layout or a non-text control matters. Iframes: attach inside them.
4. **Diff vs memory.** New / changed / gone / same. “Same” means skip rewriting the screen file. “New” means append. If the live screen contradicts a file, live wins; mark the old line `stale` with the date — do not silently delete history.
5. **Write before the next click.**
   - `screens/<screen-id>.md`: heading, URL pattern, tabs, field table (label, role, live locator, required, validation text), primary actions, bilingual labels if both show.
   - `graph.md`: one row per hop: `from` → `control label` → `to` (observed URL/title). Include dead ends (`no-op`, `disabled`, `wrong app`).
   - Case file: only the path for *this* id, data you typed, expected you **saw**, leftover drafts.
   - `questions.md`: every `unknown` that still blocks a human.
   - `session.md`: hop number, URL, screen-id, 3–6 bullets of what was learned this hop.
6. **Choose the next click from memory + the case**, not from curiosity. Prefer a control that closes an inventory gap. Do not open unrelated modules “to learn more.”
7. **Fill** only non-secret search/filter/draft fields, synthetic values, or inventory `test_data` that is not a secret. Stop before Confirm/Submit/Approve/Release unless I explicitly allowed a UAT post for this case.

Locators: role + accessible name + section heading. One live-evaluated locator per field. No `nth-child`, no guessed CSS, no three alternatives. If three controls share a name, disambiguate by section, not by index.

## What “learn” means

Learn and keep: nav hops, screen identity, labels (all visible languages), locators that you evaluated live, disabled vs enabled, client-side validation text, toasts/banners/modals, iframe URL substrings, “this title in the inventory maps to this screen,” dead-end clicks, locator instability (`ng-` / random ids → prefer name/role).

Do not learn (leave `unknown` or ask): passwords, OTP, prod hosts, real customer/CIF/IBAN as identifiers, checker outcomes you did not see, business expected results that did not appear on screen, “probably the FX menu.”

Redact account numbers, names, and full IBAN in every markdown file you write.

## Reuse rules

- Same screen, later case or later hop: reuse `screens/<id>.md`; only record deltas.
- Same hop already in `graph.md` with the same from/label/to: do not duplicate the edge.
- Resume: if `_index.md` already has `documented`/`walked`/`filled` for a case, skip it unless I asked to re-walk.
- Existing WebDriver/Gherkin/Playwright: grep for the case id/title first. Copy locators as grade `from-suite`, then confirm live. Do not rewrite that suite as `bh` snippets.

## Stop

**This case:** login wall, unknown URL after the skill’s resolution list, wrong app, native dialog you would have to guess, destructive confirm, entitlement missing.

**This run:** CDP down, prod, I have not named the env, or you would need secrets.

When you stop, memory must already be saved. Do not keep the learned graph only in chat.

## End of run

Print a short recap: cases touched, screens created/updated, graph edges added, open questions, leftover UAT drafts to cancel. Point to `_index.md` and `session.md`. Do not patch the inventory unless I asked, and then only `observed` fields.

Start by reading durable memory (or saying it is empty), then `--airgap-check` / `bh.cmd browser` if needed, then hop 1.
---
