"""Where the Windows program starts: PyInstaller needs a script, not an entry point."""

import sys

if sys.platform == "win32" and sys.argv[1:] == ["--hold-session"]:
    # The process of a session (see shell_hub/sessions/start.py), not a command to type.
    from shell_hub.sessions.holder import main as hold

    hold()
    sys.exit()

from shell_hub.cli import main

sys.exit(main())
