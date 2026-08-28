import os, sys
from io import StringIO

# Windows default stdout/stderr encoding is cp1252
# which can't encode the 🐴 marker helpers prepend to tab titles.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try: _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception: pass

from .admin import ensure_daemon, restart_daemon
from .helpers import *

HELP = """bh-airgap — dedicated Chromium-based browser on loopback CDP.

  bh.cmd -c "print(page_info())"
  bh.cmd --reload     stop the daemon so the next call starts fresh
"""

USAGE = """Usage:
  bh.cmd -c "print(page_info())"
"""


def main():
    args = sys.argv[1:]
    if args[:1] in (["-h"], ["--help"]):
        print(HELP)
        return
    if args[:1] == ["--reload"]:
        restart_daemon()
        print("daemon stopped — will restart fresh on next call")
        return
    if args[:1] == ["--debug-clicks"]:
        os.environ["BH_DEBUG_CLICKS"] = "1"
        args = args[1:]
    if args:
        sys.exit(USAGE)
    if sys.stdin.isatty():
        sys.exit(USAGE)
    code = sys.stdin.read()
    sys.stdin = StringIO(code)
    if not code.strip():
        sys.exit(USAGE)
    try:
        ensure_daemon()
    except RuntimeError as e:
        print(f"bh: {e}", file=sys.stderr)
        sys.exit(1)
    exec(code, globals())


if __name__ == "__main__":
    main()
