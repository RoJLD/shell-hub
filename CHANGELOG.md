# Changelog

The version lives in `src/shell_hub/__init__.py` and goes up with every change merged into `main` that a user
can see, so that `hub --version` tells which one is installed.

## 0.3.0 (2026-12-25)

- `hub doctor`: what this machine and shell give the hub.
- `hub init --refresh`: write the seed files again from the installed version.
- 22 seed recipes marked verified after a real run in CI (bash, Git Bash, Windows PowerShell 5.1, PowerShell 7, cmd).
- `hub translate` says that it is waiting for the model.

## 0.2.0 (2026-12-25)

- `hub translate` and `hub missing`; an exact word ranks first in the search.

## 0.1.0 (2026-12-25)

- The `hub` command, the recipe format, 37 seed recipes, the Ctrl+G bindings for PowerShell, bash and zsh.
