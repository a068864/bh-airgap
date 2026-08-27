# bh-airgap

Local Edge/Chrome harness. Dedicated profile, loopback CDP (`127.0.0.1:9333`). Python stdlib only — no pip, no venv, no cloud.

Helpers are pre-imported; `airgap.py` starts the dedicated browser and daemon before running your snippet.

## Requirements

- Python 3.11+ 
- Microsoft Edge, Chrome, or Chromium already installed

No admin rights for the install itself. Nothing is written to Program Files or the registry.

## Install

Copy the repo. Then:

```bat
py -3.12 airgap.py install
bh.cmd --airgap-check
```

macOS/Linux: `python3 airgap.py install` then `./bh --airgap-check`. Use a 3.11+ interpreter (`PYTHON=/path/to/python3.12 ./bh` if `python3` is too old).

`install` copies the skill to `~/.config/bh/skills/bh-airgap/` (absolute `bh.cmd` / `bh` path stamped in).

Launcher is `bh.cmd` (Windows) or `./bh` (macOS/Linux), from the repo root.

## Check that it works

`--airgap-check` reports Python, browser path, CDP, and skill. It does **not** start Edge.

```bat
bh.cmd --airgap-check
bh.cmd edge
bh.cmd --airgap-check
```

Success looks like `dedicated browser ready: ... at http://127.0.0.1:9333` and `cdp live: True`.

If Edge never opens CDP, stop. Managed Edge with `RemoteDebuggingAllowed=false` cannot be overridden from this repo. On Edge, inspect `edge://policy`. Using the harness often needs a policy exception for remote debugging, and sometimes AppLocker/WDAC allowlisting for Python.

## Usage

```bat
bh.cmd edge
bh.cmd -c "print(page_info())"
bh.cmd -c "new_tab('https://example.com'); wait_for_load(); print(page_info())"
bh.cmd script.py
bh.cmd --reload
```

cmd.exe has no bash heredocs. Always `-c`.

- First navigation is `new_tab(url)`, not `goto_url(url)`.
- After navigation, `wait_for_load()`. For SPAs, also `wait_for_element(...)` / `wait_for_network_idle()`.
- `new_tab()` / `switch_tab()` attach without changing Edge's visible tab. Call `activate_tab(target)` only if the page must be on screen.
- If the current tab is stale or internal (`about:blank`, `edge://`), `ensure_real_tab()`.
- Raw CDP: `cdp("Domain.method", ...)`.
- `--reload` stops the daemon so the next call starts on current code.
- Task-specific helpers go in `data/agent-workspace/agent_helpers.py`.

Use this when the task needs click, type, navigate, or JS rendering. For a public HTTP fetch, use `curl`. Do not attach to the default Edge profile. This profile is empty: stop at a login wall; do not type passwords.

### Page workflow

Prefer the accessibility tree over screenshots:

1. `cdp("Accessibility.getFullAXTree")["nodes"]` — role, name, `backendDOMNodeId`
2. Box center from `cdp("DOM.getBoxModel", backendNodeId=n)["model"]["content"]`
3. `click_at_xy(x, y)` — if the point is off-viewport, scroll first
4. Confirm with `js(...)` or `page_info()`

Fall back to `js(...)` for canvas / odd widgets. Screenshot when layout or images matter.

Useful helpers: `page_info()`, `js()`, `type_text()`, `fill_input()`, `press_key()`, `list_tabs()`, `switch_tab()`, `capture_screenshot()`, `wait_for_element()`, `wait_for_network_idle()`.

Agent workflow detail lives in `SKILL.md`.

## Not included

No pip packages, cloud browsers, auth, telemetry, recordings, video export, or PyPI updates.

## Layout


| Path               | Role                                         |
| ------------------ | -------------------------------------------- |
| `airgap.py`        | install / lockdown / launch                  |
| `bh` / `bh.cmd`    | wrappers around `airgap.py`                  |
| `src/bh/`          | CDP helpers, daemon, stdlib WebSocket client |
| `data/`            | harness home (`BH_HOME`)                     |
| `browser-profile/` | dedicated Edge/Chrome profile                |
| `SKILL.md`         | agent skill (copied on `install`)            |
| `test_airgap.py`   | stdlib CDP + lockdown checks                 |


Browser binary override: `BH_BROWSER_PATH`. CDP port override: `BH_AIRGAP_PORT` (default 9333).

An existing CDP session on 9333 is reused even if a different browser is now preferred. Close that browser if you need a fresh Edge.

## Tests

```bash
python3 test_airgap.py
```

