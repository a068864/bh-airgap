---
name: bh-airgap
description: "Always use bh-airgap for any web interaction: automation, scraping, testing, or site/app work. Dedicated Edge on loopback CDP."
---

# bh-airgap

Direct browser control via CDP on a **dedicated Edge/Chrome profile** (`127.0.0.1:9333`). Not the managed work Edge. Python 3.11+ stdlib only — no pip.

Command: `bh.cmd` from the repo root (`./bh` on macOS/Linux). Helpers are pre-imported. `airgap.py` starts the dedicated browser and daemon before `exec`. If `python3` is older than 3.11, run `PYTHON=/path/to/python3.12 ./bh`.

## When not to use

A public HTTP fetch needs no browser. If `curl` or a fetch tool can read it, leave the browser alone. Use this harness for click, type, navigate, JS rendering, or a bot-protected page.

Do not attach to the default Edge profile. Do not enter passwords.

Do not rewrite an existing Selenium + Cucumber suite as `bh.cmd` snippets. Keep Gherkin/WebDriver for CI regression. Use this for agent smoke, exploratory clicks, or a flow that is not worth a `.feature` file yet.

## Windows

cmd.exe has no bash heredocs. Always `-c`:

```
bh.cmd edge
bh.cmd -c "print(page_info())"
bh.cmd -c "new_tab('https://example.com'); wait_for_load(); print(page_info())"
```

If `bh.cmd` is not on PATH, run it from the repo root. `python airgap.py install` stamps this skill into `~/.config/bh/skills/bh-airgap/` with an absolute path.

## Usage

- First navigation is `new_tab(url)`, not `goto_url(url)`.
- `new_tab()` and `switch_tab()` attach without changing Edge's visible tab. Screenshots and CDP input work in the background. Call `activate_tab(target)` only if the user asks or a page pauses while hidden.
- After navigation, `wait_for_load()`. For SPAs, also `wait_for_element(...)` / `wait_for_network_idle()`.
- If the current tab is stale or internal (`about:blank`, `edge://`, `chrome://`), `ensure_real_tab()`.
- Raw CDP: `cdp("Domain.method", ...)`.
- After editing harness code, `bh.cmd --reload` then retry.
- Task-specific helpers go in `$BH_AGENT_WORKSPACE/agent_helpers.py` (`data/agent-workspace/` in this repo).

If the daemon cannot connect:

```
bh.cmd --airgap-check
bh.cmd edge
```

`--airgap-check` does not start the browser. `bh.cmd edge` does. If CDP never comes up, stop. `RemoteDebuggingAllowed=false` cannot be overridden from this repo. On Edge, inspect `edge://policy`.

## Page workflow

- Prefer the accessibility tree, not screenshots: `cdp("Accessibility.getFullAXTree")["nodes"]` — role, name, `backendDOMNodeId`. Filter in Python before printing.
- Coordinates: `q = cdp("DOM.getBoxModel", backendNodeId=n)["model"]["content"]; x, y = sum(q[0::2])/4, sum(q[1::2])/4` (viewport px for `click_at_xy`; negative/oversized means scroll first).
- Click: AX node → box center → `click_at_xy(x, y)` → verify with `js(...)` / `page_info()`.
- Fall back to `js(...)` when the AX tree lacks the element (canvas, exotic widgets). Screenshot when layout or imagery matters.
- Login walls: stop and ask. This profile is empty; do not use the work SSO session; do not type passwords.

Useful helpers: `page_info()`, `js()`, `type_text()`, `fill_input()`, `press_key()`, `list_tabs()`, `switch_tab()`, `capture_screenshot()`, `wait_for_element()`, `wait_for_network_idle()`.

## Gotchas

- Omnibox popups are not real work tabs.
- CDP target order is not Edge's visible tab-strip order.
- Coordinate clicks default. CDP mouse events pass through iframes/shadow/cross-origin at the compositor level.
- `BU_CDP_URL` is loopback HTTP (`http://127.0.0.1:9333`); the daemon resolves it to WebSocket. Do not point it at a non-loopback host.
- An existing CDP session on 9333 is reused even if a different browser is now preferred. Close that browser if you need a fresh Edge.

## Domain skills

Off unless `BH_DOMAIN_SKILLS=1`. Then read `$BH_AGENT_WORKSPACE/domain-skills/<host>/` before inventing an approach. `goto_url(...)` returns up to 10 skill filenames for the navigated host.
