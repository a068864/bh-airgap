---
name: bh-airgap
description: >-
  Drive a dedicated Chromium-based browser over loopback CDP.
  Use for click, type, navigate, JS rendering, screenshots, live XPaths,
  or smoke of a browser UI. Do not use for public HTTP (curl), the managed
  work browser, or passwords.
---

# bh-airgap

Helpers are pre-imported.

```
bh.cmd -c "new_tab('https://example.com'); wait_for_load(); print(page_info())"
```

Daemon down: `bh.cmd --airgap-check` then `bh.cmd browser`. After harness edits: `bh.cmd --reload`.

## Do not

- Work SSO. Empty profile: stop at a login wall and ask
- Rewrite an existing Gherkin/WebDriver suite as snippets
- Point `BU_CDP_URL` at a non-loopback host
- Parse `data/tmp/page.html` for XPaths — use the live DOM

## Run

- First navigation: `new_tab(url)`, not `goto_url(url)`. Then `wait_for_load()`. SPAs: `wait_for_element(...)` / `wait_for_network_idle()`
- Stale / `about:blank` / `chrome://`: `ensure_real_tab()`
- `new_tab()` / `switch_tab()` do not change the visible tab. `activate_tab(target)` only if the user asks or the page pauses while hidden
- Site helpers: `$BH_AGENT_WORKSPACE/agent_helpers.py`. Host notes if `BH_DOMAIN_SKILLS=1`: `$BH_AGENT_WORKSPACE/domain-skills/<host>/`
- Sparse normalized QA inventory (missing URLs/steps/locators): `.cursor/skills/qa-discover/SKILL.md`. Write findings MD. Do not invent specifics.

## Page workflow

1. `cdp("Accessibility.getFullAXTree")["nodes"]` — role, name, `backendDOMNodeId`. Filter in Python before printing
2. `q = cdp("DOM.getBoxModel", backendNodeId=n)["model"]["content"]; x, y = sum(q[0::2])/4, sum(q[1::2])/4`
3. Off-viewport (negative/oversized): scroll first. Then `click_at_xy(x, y)`
4. Confirm with `js(...)` or `page_info()`

AX miss → `js(...)`. Layout/images → `capture_screenshot()` (`full=True` beyond viewport). Live XPaths → `js()` + `document.evaluate`. Typed field (React/Vue): `fill_input`, not `type_text`.

## Gotchas

- Omnibox popups are not work tabs. CDP target order is not the tab strip
- Coordinate clicks default; CDP mouse passes through iframes/shadow at the compositor
- CDP sees the local browser tab only (not Citrix/RDP)
