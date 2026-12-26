"""Where the Windows program starts: PyInstaller needs a script, not an entry point."""

import sys

from shell_hub.cli import main

sys.exit(main())
