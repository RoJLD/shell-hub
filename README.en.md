# shell-hub

[Français](README.md) · Guides, in French: [writing a recipe](docs/ecrire-une-recette.md) ·
[troubleshooting](docs/depannage.md)

One memory of favourite commands for every shell. A recipe is an intent ("see what listens on a port") with its
spelling for each shell. Recipes are YAML files in a folder kept in git. `hub` finds them and puts the command
on your line: it never runs anything itself.

This is the first step of the hub of shells: the command memory alone, without the session kernel.

## Install

Python 3.10 or later.

```
pip install .
hub init
```

To upgrade without touching the other packages of the machine:

```
python -m pip install --force-reinstall --no-deps git+https://github.com/RoJLD/shell-hub
hub --version
```

`--force-reinstall` replaces the package even when the version number has not changed, and `--no-deps` leaves
PyYAML and the rest in place.

`hub init` writes the seed recipes into `~/.hub/recipes` (or `$HUB_HOME/recipes`) and never overwrites a file.
To keep the folder in git: `git -C ~/.hub init`. The intents of the seed recipes are in French.

## The Ctrl+G key

| Shell | Line to add | File |
| --- | --- | --- |
| PowerShell 5.1 and 7 | `Invoke-Expression (& hub shell-init pwsh \| Out-String)` | `$PROFILE` |
| bash (Git Bash, WSL, Linux) | `eval "$(hub shell-init bash)"` | `~/.bashrc` |
| zsh | `eval "$(hub shell-init zsh)"` | `~/.zshrc` |

Ctrl+G opens the picker. What is already typed on the line is the search. `hub` asks for the parameters, then
replaces the line with the command: you are the one who presses Enter. The list is `fzf` when it is installed, and
a numbered list otherwise.

## Commands

| Command | What it does |
| --- | --- |
| `hub find port` | Searches, ignoring accents and case |
| `hub show port-listen` | Shows a recipe with all its spellings |
| `hub show port-listen --shell cmd -p port=3000` | Prints the command alone |
| `hub add <id> "<intent>" --bash "…" --pwsh "…" -p name=default -t tag` | Adds a recipe to `local.yaml` |
| `hub verify <id>` | Records that the recipe works in the current shell |
| `hub check` | Validates the recipe folder |
| `hub doctor` | Tells what the machine and the shell give the hub, and changes nothing |
| `hub missing --shell cmd` | Lists the recipes with no spelling for a shell |
| `hub translate <id> --to cmd` | Asks a model for the spelling in another shell, then asks you to confirm |
| `hub history --shell pwsh` | Sorts the history and writes nothing: commands typed often and still in use, folders you go to, lines written by tools. `--sort count` or `recent`, `--recent 2000` for the end of the file |
| `hub stats` | Counts the picks per day, to know whether the tool is of use |

`hub <command> --help` gives the options of each command, with examples.

## Settings

These are environment variables, all optional.

| Variable | What it does |
| --- | --- |
| `HUB_LANG` | `fr` puts the help of `hub` in French; English without it. The other messages are in English only for now |
| `HUB_HOME` | The hub's folder, instead of `~/.hub` |
| `HUB_SHELL` | The shell to write for when `--shell` is not given |
| `HUB_NO_FZF` | Keeps the numbered list even when `fzf` is installed |
| `HUB_TRANSLATOR`, `HUB_MODEL` | The translator and its model: see [Translating a recipe](#translating-a-recipe) |

## Recipe format

```yaml
- id: port-listen
  intent: See what listens on a port
  tags: [network, port]
  params:
    port: {default: "8080", help: Port number}
  variants:
    bash: ss -ltnp | grep ':{{port}} '
    pwsh: Get-NetTCPConnection -LocalPort {{port}} -State Listen
    cmd: netstat -ano | findstr LISTENING | findstr :{{port}}
  verified: [pwsh]
```

- `variants` takes `any`, `bash`, `zsh`, `fish`, `pwsh`, `cmd` and `nu`. `any` is for every shell; zsh and fish
  fall back to `bash` when they have no spelling of their own.
- `{{name}}` is a parameter. Other braces (a PowerShell block, Docker's `{{.Names}}` template) stay as written.
- `quote: true` on a parameter (a path, an address) puts its value in quotes when the shell would split it: a
  space, a `&`. A value already written for the shell (quotes, escapes, an expression) stays as typed; an address,
  often pasted from elsewhere, is always taken as text, `$` included. The parameter therefore takes one path; to
  give two, write their quotes: `"a.log" "b.log"`. Do not use it on a parameter that expects several words, such as
  the command of an alias. In a PowerShell spelling, a parameter followed by text goes between quotes in the
  recipe: `"{{path}}\*.log"`.
- `verified` lists the shells where someone has seen the command work. A recipe nobody has checked says so when it
  is picked.
- `danger: true` marks a command that deletes or overwrites.

## Translating a recipe

`hub translate tail-follow --to cmd` sends the intent and the known spellings to a model, shows its proposal and
asks you to confirm. Nothing is recorded without a "y", and a recorded spelling stays unverified until
`hub verify`. A proposal is refused outright when it drops a parameter, invents one, looks like a secret, or when
the model answers that there is no faithful equivalent. `--dry-run` prints the proposal and writes nothing.

Choose the translator with `--with` or the `HUB_TRANSLATOR` variable:

| Value | What is called |
| --- | --- |
| `anthropic` | The Claude API through the official SDK: `pip install "shell-hub[anthropic]"`, then `ant auth login` or `ANTHROPIC_API_KEY` ([ant CLI](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)). Model `claude-opus-5-6`, changed with `HUB_MODEL`. |
| `ollama run <model>` | A local model, with no account and no network |
| `claude -p` | Claude Code in non-interactive mode |
| any other command | It gets the request on its input and answers on its output |

Without a setting, `hub` takes `anthropic` when the SDK is installed, else `claude -p` when it is present. With
`anthropic`, the automatic fallback to another model after a refusal is on, and `claude-opus-5-6` requires a 30-day
data retention on the account.

## Secrets

A spelling that looks like a secret (token, password, key) is refused by `hub add` and reported by `hub check`.
`hub history` drops such lines before counting. The usage log (`~/.hub/usage.jsonl`) keeps only the date, the
recipe's id and the shell.

## Status

- CI runs on Linux, Windows and macOS: the `pytest` suite, then 22 of the 37 seed recipes for real in bash, Git
  Bash, Windows PowerShell 5.1, PowerShell 7 and cmd (`tests/smoke_seeds.py`). These 22 are marked verified.
- After an upgrade of `hub`, `hub init --refresh` brings the corrected seed recipes to a folder that already exists.
  A seed file that differs is kept beside it, as `.bak`.
- The other 15 do not run in CI: they kill a process, or need a network, a service or a terminal. They stay
  unverified.
- Not yet seen by hand: Ctrl+G in PowerShell, Git Bash, WSL and zsh, and a real model call by `hub translate`.
- Under WSL, `hub` is installed separately, in the Python of the distribution.

## Tests

```
pip install -e ".[dev]"
pytest
```

## Working in lots

The work is cut into lots that move at the same time without touching the same files. The rules are in
[CONTRIBUTING.md](CONTRIBUTING.md), the inventory in `notes/graph/nodes/`, the vision and the milestones in
`docs/specs/2026-12-25-shell-hub-vision.md`.
