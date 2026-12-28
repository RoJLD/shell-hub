- `hub sessions open` opens a shell that goes on when its window is closed, on Windows: PowerShell 5.1 and 7, Git Bash,
  WSL, or any program. The same command finds it again from another window; F12 leaves it.
- `hub sessions` lists them, `detach`, `rename` and `close` act on them.
- After a restart of Windows, `hub sessions open <name>` starts the session again with the same shell, in the folder and
  the Python virtual environment it was in. See `docs/sessions.md`, also for who may reach a session.
