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

Daemon down: `bh.cmd --airgap-check` then `bh.cmd browser`. After harness edits: `bh.cmd --reload`. Stop everything: `bh.cmd stop`.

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

## Page workflow

1. `ax_nodes(role=..., name=...)` — filtered AX tree (`role`, `name`, `backendDOMNodeId`)
2. Off-viewport: `click_node` scrolls first. Or `scroll_into_view(selector)` then `click_selector(selector)`
3. Confirm with `js(...)` or `page_info()`

AX miss → `js(...)`. Layout/images → `capture_screenshot()` (`full=True` beyond viewport). Live XPaths → `js()` + `document.evaluate`. Typed field (React/Vue): `fill_input`, not `type_text`. Native alert/confirm/prompt: `handle_dialog()`. `<select>`: `select_option(selector, value)`. SPA URL/text: `wait_for_url(...)` / `wait_for_text(...)`.

## Gotchas

- Omnibox popups are not work tabs. CDP target order is not the tab strip
- Coordinate clicks default; CDP mouse passes through iframes/shadow at the compositor. `click_selector` / `click_node` bring the attached tab to the front first.
- CDP sees the local browser tab only (not Citrix/RDP)
