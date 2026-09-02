# bh-airgap

Local Chromium-based harness. Dedicated profile, loopback CDP (`127.0.0.1:9333`). Python stdlib only — no pip, no venv, no cloud.

Helpers are pre-imported; `airgap.py` starts the dedicated browser and daemon before running your snippet.

## Requirements

- Python 3.11+
- A Chromium-based browser already installed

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

`--airgap-check` reports Python, browser path, CDP, and skill. It does **not** start the browser.

```bat
bh.cmd --airgap-check
bh.cmd browser
bh.cmd --airgap-check
```

Success looks like `dedicated browser ready: ... at http://127.0.0.1:9333` and `cdp live: True`.

If CDP never comes up, stop. Managed Chromium-based browsers with `RemoteDebuggingAllowed=false` cannot be overridden from this repo. Inspect `chrome://policy`. Using the harness often needs a policy exception for remote debugging, and sometimes AppLocker/WDAC allowlisting for Python.

## Usage

```bat
bh.cmd browser
bh.cmd -c "print(page_info())"
bh.cmd -c "new_tab('https://example.com'); wait_for_load(); print(page_info())"
bh.cmd script.py
bh.cmd --reload
```

cmd.exe has no bash heredocs. Always `-c`.

- First navigation is `new_tab(url)`, not `goto_url(url)`.
- After navigation, `wait_for_load()`. For SPAs, also `wait_for_element(...)` / `wait_for_network_idle()`.
- `new_tab()` / `switch_tab()` attach without changing the visible tab. Call `activate_tab(target)` only if the page must be on screen.
- If the current tab is stale or internal (`about:blank`, `chrome://`), `ensure_real_tab()`.
- Raw CDP: `cdp("Domain.method", ...)`.
- `--reload` stops the daemon so the next call starts on current code.
- Task-specific helpers go in `data/agent-workspace/agent_helpers.py`.

Use this when the task needs click, type, navigate, or JS rendering. For a public HTTP fetch, use `curl`. Do not attach to the default browser profile. This profile is empty: stop at a login wall; do not type passwords.

Agent workflow (AX-tree click, screenshots, live XPaths) lives in `SKILL.md`. Incomplete normalized QA lists (missing URLs/steps/locators): `.cursor/skills/qa-discover/SKILL.md`. Learn-on-every-hop prompt: `.cursor/skills/qa-discover/PROMPT-learn-navigate.md`.

## Not included

No pip packages, cloud browsers, auth, telemetry, recordings, video export, or PyPI updates.

## Layout

| Path               | Role                                         |
| ------------------ | -------------------------------------------- |
| `airgap.py`        | install / lockdown / launch                  |
| `bh` / `bh.cmd`    | wrappers around `airgap.py`                  |
| `src/bh/`          | CDP helpers, daemon, stdlib WebSocket client |
| `data/`            | harness home (`BH_HOME`)                     |
| `browser-profile/` | dedicated Chromium-based profile             |
| `SKILL.md`         | agent skill (copied on `install`)            |
| `.cursor/skills/qa-discover/SKILL.md` | draft skill: sparse QA inventory → live page → findings MD |
| `test_airgap.py`   | stdlib CDP + lockdown checks                 |

Browser binary override: `BH_BROWSER_PATH`. CDP port override: `BH_AIRGAP_PORT` (default 9333).

An existing CDP session on 9333 is reused even if a different browser is now preferred. Close that browser if you need a fresh profile.

## Tests

```bash
python3 test_airgap.py
```
