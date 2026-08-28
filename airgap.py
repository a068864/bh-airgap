"""Local Chromium-based harness. Dedicated profile, loopback CDP, stdlib only.

  python airgap.py install    # stamp skill with absolute launcher path
  bh.cmd -c "print(page_info())"
"""
from __future__ import annotations

import io
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
CDP_PORT = int(os.environ.get("BH_AIRGAP_PORT") or "9333")
BLOCKED_CLI = {
    "auth": "cloud login is disabled",
    "--update": "PyPI updates are disabled",
    "video": "recordings and video export are disabled",
}
CLOUD_MARKERS = (
    "start_remote_daemon(",
    "stop_remote_daemon(",
    "sync_local_profile(",
    "list_cloud_profiles(",
)
LOOPBACK = {"127.0.0.1", "localhost", "::1", "0:0:0:0:0:0:0:1"}
WIN_BROWSERS = (
    r"Microsoft\Edge\Application\msedge.exe",
    r"Google\Chrome\Application\chrome.exe",
    r"Chromium\Application\chrome.exe",
)
SKILL_NAME = "bh-airgap"


def need_py() -> None:
    if sys.version_info < (3, 11):
        sys.exit(
            f"airgap: Python 3.11+ required, found {sys.version.split()[0]}. "
            "On Windows use: py -3.12 airgap.py install"
        )


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform != "win32":
        try:
            os.chmod(path, 0o700)
        except OSError:
            pass
    return path


def data_dir() -> Path:
    return ensure_dir(HERE / "data")


def profile_dir() -> Path:
    return ensure_dir(HERE / "browser-profile")


def cdp_url() -> str:
    return f"http://127.0.0.1:{CDP_PORT}"


def apply_lockdown(env: dict) -> dict:
    env["BH_TELEMETRY"] = "0"
    env["BROWSER_HARNESS_TELEMETRY"] = "0"
    env["ANONYMIZED_TELEMETRY"] = "false"
    env["BH_UPDATE_CHECK"] = "0"
    env["BH_RECORD"] = "0"
    env["BH_HOME"] = str(data_dir())
    env["BH_AGENT_WORKSPACE"] = str(data_dir() / "agent-workspace")
    env["BU_CDP_URL"] = cdp_url()
    env["BU_NAME"] = env.get("BU_NAME") or "airgap"
    src = str(HERE / "src")
    parts = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != src]
    env["PYTHONPATH"] = os.pathsep.join([src, *parts])
    for k in (
        "BROWSER_USE_API_KEY", "BU_AUTOSPAWN", "BU_BROWSER_ID",
        "BU_CDP_WS", "BH_POSTHOG_HOST",
    ):
        env.pop(k, None)
    return env


def is_loopback_url(url: str) -> bool:
    p = urlparse(url)
    if p.scheme not in {"http", "ws"}:
        return False
    host = (p.hostname or "").lower()
    if host in LOOPBACK:
        return True
    try:
        info = socket.getaddrinfo(host, p.port or 0, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return False
    return all(sa[0] in LOOPBACK or sa[0].startswith("127.") for *_, sa in info)


def blocked_cli(args: list[str]) -> str | None:
    if not args:
        return None
    if args[0] in BLOCKED_CLI:
        return BLOCKED_CLI[args[0]]
    if args[:2] == ["telemetry", "enable"]:
        return "telemetry cannot be enabled"
    if args[:2] == ["recordings", "enable"]:
        return "recordings cannot be enabled"
    return None


def code_is_disallowed(code: str) -> str | None:
    for marker in CLOUD_MARKERS:
        if marker in code:
            return f"cloud helper {marker.split('(', 1)[0]} is disabled"
    if "start_recording(" in code:
        return "start_recording is disabled"
    return None


def find_browser() -> Path | None:
    raw = (os.environ.get("BH_BROWSER_PATH") or os.environ.get("BH_CHROME_PATH") or os.environ.get("CHROME_PATH") or "").strip()
    if raw:
        p = Path(raw).expanduser()
        return p if p.is_file() else None
    if sys.platform == "darwin":
        names = (
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        )
        return next((Path(n) for n in names if Path(n).is_file()), None)
    if sys.platform == "win32":
        bases = [
            os.environ.get("PROGRAMFILES", r"C:\Program Files"),
            os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
            os.environ.get("LOCALAPPDATA", ""),
        ]
        for rel in WIN_BROWSERS:
            for b in bases:
                if not b:
                    continue
                p = Path(b) / rel
                if p.is_file():
                    return p
        return None
    for name in ("microsoft-edge", "google-chrome-stable", "google-chrome", "chromium"):
        w = shutil.which(name)
        if w:
            return Path(w)
    return None


def cdp_ready(timeout: float = 0.6) -> dict | None:
    try:
        with urllib.request.urlopen(f"{cdp_url()}/json/version", timeout=timeout) as r:
            return json.loads(r.read())
    except (OSError, urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return None


def launch_browser() -> None:
    browser = find_browser()
    if browser is None:
        sys.exit("airgap: no Chromium-based browser found. Set BH_BROWSER_PATH")
    cmd = [
        str(browser),
        f"--user-data-dir={profile_dir()}",
        f"--remote-debugging-port={CDP_PORT}",
        "--remote-debugging-address=127.0.0.1",
        "--remote-allow-origins=*",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-sync",
        "--disable-extensions",
        "about:blank",
    ]
    kwargs: dict = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS  # type: ignore[attr-defined]
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen(cmd, **kwargs)
    except OSError as e:
        sys.exit(f"airgap: failed to launch {browser}: {e}")


def ensure_browser(wait: float = 20.0) -> dict:
    info = cdp_ready()
    if info:
        return info
    launch_browser()
    deadline = time.time() + wait
    while time.time() < deadline:
        info = cdp_ready()
        if info:
            return info
        time.sleep(0.25)
    sys.exit(
        f"airgap: browser did not open CDP on {cdp_url()}. Managed Chromium-based "
        "browsers likely have RemoteDebuggingAllowed=false. Request an exception or stop."
    )


def prepare_src() -> None:
    sys.path.insert(0, str(HERE / "src"))


def task_from_argv(argv: list[str]) -> tuple[list[str], str | None]:
    if argv[:1] == ["-c"]:
        return [], " ".join(argv[1:])
    if len(argv) == 1 and argv[0].endswith(".py") and Path(argv[0]).is_file():
        return [], Path(argv[0]).read_text(encoding="utf-8")
    return argv, None


def airgap_check() -> int:
    apply_lockdown(os.environ)
    problems = []
    if not is_loopback_url(os.environ["BU_CDP_URL"]):
        problems.append(f"BU_CDP_URL is not loopback: {os.environ['BU_CDP_URL']}")
    if os.environ.get("BROWSER_USE_API_KEY"):
        problems.append("BROWSER_USE_API_KEY is still set")
    browser = find_browser()
    print(f"python: {sys.version.split()[0]}")
    print(f"browser: {browser or 'NOT FOUND'}")
    print(f"cdp: {os.environ['BU_CDP_URL']}")
    print(f"home: {os.environ['BH_HOME']}")
    info = cdp_ready()
    print(f"cdp live: {bool(info)}")
    if info:
        print(f"version: {info.get('Browser', '?')}")
    prepare_src()
    try:
        from bh._cdp import CDPClient  # noqa: F401
        print("cdp: ok")
    except ImportError as e:
        problems.append(f"cdp client missing ({e})")
    skill = skill_dest() / "SKILL.md"
    print(f"skill: {'ok' if skill.is_file() else 'missing (re-run install)'}")
    if problems:
        print("FAIL: " + "; ".join(problems), file=sys.stderr)
        return 1
    print("airgap-check: ok")
    return 0


def run_harness(argv: list[str], code: str | None) -> None:
    ensure_browser()
    prepare_src()
    if code is not None:
        sys.stdin = io.StringIO(code)
        sys.argv = [sys.argv[0]]
    else:
        sys.argv = [sys.argv[0], *argv]
    from bh.run import main as harness_main
    harness_main()


def bh_cmd() -> Path:
    return HERE / ("bh.cmd" if sys.platform == "win32" else "bh")


def skill_dest() -> Path:
    return Path.home() / ".config" / "bh" / "skills" / SKILL_NAME


def skill_text(*, stamp_cmd: bool = False) -> str:
    text = (HERE / "SKILL.md").read_text(encoding="utf-8")
    if stamp_cmd:
        text = text.replace("bh.cmd", str(bh_cmd().resolve()))
    return text


def install_skill() -> Path:
    dest = skill_dest()
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "SKILL.md").write_text(skill_text(stamp_cmd=True), encoding="utf-8")
    print(f"skill: {dest / 'SKILL.md'}")
    return dest


def install() -> None:
    need_py()
    install_skill()
    print("install ok. Next: bh.cmd --airgap-check")


def run(argv: list[str]) -> None:
    need_py()
    apply_lockdown(os.environ)
    if not is_loopback_url(os.environ["BU_CDP_URL"]):
        sys.exit("airgap: BU_CDP_URL must be loopback")
    if argv[:1] == ["--airgap-check"]:
        sys.exit(airgap_check())
    if argv[:1] in (["browser"], ["chromium"], ["edge"], ["chrome"]):
        info = ensure_browser()
        print(f"dedicated browser ready: {info.get('Browser', '?')} at {cdp_url()}")
        return
    reason = blocked_cli(argv)
    if reason:
        sys.exit(f"airgap: {reason}")
    argv, code = task_from_argv(argv)
    if code is None and not argv and not sys.stdin.isatty():
        code = sys.stdin.read()
    if code:
        reason = code_is_disallowed(code)
        if reason:
            sys.exit(f"airgap: {reason}")
    run_harness(argv, code)


def main() -> None:
    argv = sys.argv[1:]
    if argv[:1] == ["install"]:
        install()
    else:
        run(argv)


if __name__ == "__main__":
    main()
