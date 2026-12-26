# Changelog

The version lives in `src/shell_hub/__init__.py` and goes up with every change merged into `main` that a user
can see, so that `hub --version` tells which one is installed. Entries are gathered from `changes/` by
`python tools/release.py <version>`.

## 0.4.0 (2026-12-26)

- `hub update` installs the latest version with the tool that installed this one (pip, pipx or uv); `--check` only
  says whether there is one. On Windows it goes on in a new window, since hub cannot be replaced while it runs.
- Each version comes with packages on its GitHub release: a wheel for pipx or uv, and a Windows program that scoop
  installs without Python.
- More secrets are recognised, so left out of `hub history` and refused by `hub add`: tokens of some thirty services,
  passwords in an address (`redis://:password@host`), `curl -u user:password`, `mysql -p`, `sshpass`, `docker login -p`,
  basic authentication headers, webhooks and signed addresses, PGP and PuTTY private keys.
- A command that names its secret instead of holding it (`--token $TOKEN`, `--password {{password}}`) is no longer taken
  for a leak.
- `hub doctor` says how hub was installed.

## 0.3.3 (2026-12-26)

- `hub history` sorts instead of only counting. Commands come first, ranked by a score where each use counts
  for less the older it is; `--sort count` and `--sort recent` give the other two orders, `--recent LINES` reads
  only the end of the file.
- Moves to a folder (`cd`, `Set-Location`, `pushd`) are counted apart, the same folder once whatever its case
  or quotes.
- Lines that an editor, an agent or a virtual environment writes by itself are left out (`--tools` shows them).

## 0.3.2 (2026-12-25)

- Windows: accents, quotes and spaces typed at Ctrl+G or in a parameter reach the command intact. A recipe marks
  a path or an address with `quote: true`, and the value is quoted for the shell in use.
- Such a value is one path or one address: `src tests` is now a single name. For several, quote each one yourself
  (`"src" "tests"`). In an address, `$NAME` stays text and is no longer replaced by the variable.
- A recipe's note is shown when it is picked in a shell where nobody has checked it.
- `hub init --refresh` keeps a copy (`.bak`, `.bak2`...) of a seed file you had changed.

## 0.3.1 (2026-12-25)

- PowerShell: after Ctrl+G the chosen command is drawn on a new prompt under the list. It used to be drawn on
  the old prompt line, over the top of the list.
- The list starts on its own line and shows the name of each recipe.
- The note about a spelling nobody has checked yet no longer reads like an error.

## 0.3.0 (2026-12-25)

- `hub doctor`: what this machine and shell give the hub.
- `hub init --refresh`: write the seed files again from the installed version.
- 22 seed recipes marked verified after a real run in CI (bash, Git Bash, Windows PowerShell 5.1, PowerShell 7, cmd).
- `hub translate` says that it is waiting for the model.

## 0.2.0 (2026-12-25)

- `hub translate` and `hub missing`; an exact word ranks first in the search.

## 0.1.0 (2026-12-25)

- The `hub` command, the recipe format, 37 seed recipes, the Ctrl+G bindings for PowerShell, bash and zsh.
