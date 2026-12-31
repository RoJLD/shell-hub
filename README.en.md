# shell-hub

[Français](README.md) · Guides, in French: [writing a recipe](docs/ecrire-une-recette.md) ·
[troubleshooting](docs/depannage.md)

One memory of favourite commands for every shell. A recipe is an intent ("see what listens on a port") with its
spelling for each shell. Recipes are YAML files in a folder kept in git. `hub` finds them and puts the command
on your line: it never runs anything itself.

This is the first step of the hub of shells: the command memory alone, without the session kernel.

## Install

| Where | Command |
| --- | --- |
| Anywhere, with [pipx](https://pipx.pypa.io) and Python 3.10 or later | `pipx install git+https://github.com/RoJLD/shell-hub` |
| Anywhere, with pip | `python -m pip install git+https://github.com/RoJLD/shell-hub` |
| Windows without Python, with [scoop](https://scoop.sh) | `scoop install https://github.com/RoJLD/shell-hub/releases/latest/download/shell-hub.json` |

Then, once:

```
hub init
```

To upgrade, `hub update` installs the latest version with the tool that installed this one (pip, pipx or uv);
`hub update --check` only says whether there is one. On Windows the upgrade goes on in a new window. A copy
installed by scoop is upgraded with `scoop update shell-hub`.

`hub update` exists since version 0.4.0. From an older version installed with pip, one last time:

```
python -m pip install --force-reinstall --no-deps git+https://github.com/RoJLD/shell-hub
```

`hub init` makes your store, `~/.hub/recipes` (or `$HUB_HOME/recipes`). The 60 seed recipes are read from the
installed package, so they follow its upgrades; their intents are in French. Coming from version 0.3 or older, run
`hub init` once after the upgrade: it takes out the copies the old version had made. To keep your recipes in a
private git repo: `hub sync init --remote <address>`.

## The Ctrl+G key

| Shell | Line to add | File |
| --- | --- | --- |
| PowerShell 5.1 and 7 | `. "$HOME/.hub/shell/hub.ps1"` | `$PROFILE` |
| bash (Git Bash, WSL, Linux) | `. ~/.hub/shell/hub.bash` | `~/.bashrc` |
| zsh | `. ~/.hub/shell/hub.zsh` | `~/.zshrc` |
| fish | `source ~/.hub/shell/hub.fish` | `~/.config/fish/config.fish` |
| Nushell | `source ($nu.default-config-dir \| path join hub.nu)`, after running once `hub shell-init nu \| save -f ($nu.default-config-dir \| path join hub.nu)` | `config.nu` |
| cmd with [Clink](https://chrisant996.github.io/clink/) | `hub shell-init clink > "%LOCALAPPDATA%\clink\hub.lua"` | Run it once |

`hub init` writes these scripts in `~/.hub/shell` and shows the exact line, also when `$HUB_HOME` moves that folder. The
terminal reads them without starting the hub, and the first Ctrl+G after an upgrade brings them up to date. The former
lines, with `hub shell-init`, still work, but start the hub each time a terminal opens.

Ctrl+G opens the picker. What is already typed on the line is the search. `hub` asks for the parameters, then
replaces the line with the command: you are the one who presses Enter.

The list is `fzf` when it is installed, and a built-in picker otherwise: it narrows while you type, the arrows move,
Enter chooses, Esc cancels and Tab shows the details. Ctrl+F pins the selected recipe, or takes it off: favourites,
marked `★`, stay at the top in the order you pinned them; with `fzf`, use `hub fav <id>`. `✓` marks a recipe checked in this shell, `!` a command that
deletes or overwrites. In Git Bash without `fzf`, a numbered list takes its place.

## Commands

| Command | What it does |
| --- | --- |
| `hub find port` | Searches, ignoring accents and case |
| `hub show port-listen` | Shows a recipe with all its spellings |
| `hub show port-listen --shell cmd -p port=3000` | Prints the command alone |
| `hub add <id> "<intent>" --bash "…" --pwsh "…" -p name=default -t tag` | Adds a recipe to `local.yaml` |
| `hub add <id> "<intent>" --last` | Makes a recipe of the last command typed |
| `hub add <id> "<intent>" --any "…" --project` | Keeps the recipe in the current git repo: see [Recipes of a project](#recipes-of-a-project) |
| `hub project` | Shows what the current repo keeps and what you pick in it; `trust` accepts its recipes, `ignore` leaves them out |
| `hub lot` | Shows the lot in progress in the Brain, the one the picker displays; reads its files, writes nothing: see [The lot in progress](#the-lot-in-progress) |
| `hub shift` | Plays a planned series of commands from its sheet: one at a time in Ctrl+G, with the proof expected, stopped at the first failure ([in French](docs/focus-et-quarts.md)) |
| `hub edit <id>` | Opens a recipe in your editor; a seed recipe becomes yours |
| `hub mv <id> <new id>` | Renames a recipe; `--file` moves it to another file |
| `hub rm <id>` | Removes a recipe of yours, hides a seed recipe (`--undo` shows it again) |
| `hub export -o file.yaml` | Writes your recipes to a file to pass on |
| `hub import file.yaml` | Adds the recipes of a file, without replacing yours |
| `hub tldr tar git-commit` | Makes recipes of [tldr pages](#recipes-from-tldr): `--dry-run` shows them, `--remove` takes them away |
| `hub sync` | Keeps your recipes in a private git repo, after looking for secrets |
| `hub verify <id>` | Records that the recipe works in the current shell |
| `hub check` | Validates the recipe stores |
| `hub doctor` | Tells what the machine and the shell give the hub, and changes nothing |
| `hub missing --shell cmd` | Lists the recipes with no spelling for a shell |
| `hub translate <id> --to cmd` | Asks a model for the spelling in another shell, then asks you to confirm; `--all` takes every recipe without one |
| `hub ask "<what you want to do>"` | Asks a model for a new recipe, then asks you to confirm |
| `hub explain "<command>"` | Asks a model what a command does, or a recipe by its `id`, piece by piece |
| `hub history --shell pwsh` | Sorts the history and writes nothing: commands typed often and still in use, folders you go to, lines written by tools. `--sort count` or `recent`, `--recent 2000` for the end of the file, `--since 30` for the last days when the shell writes dates (not PowerShell) |
| `hub history --add docker` | Makes a recipe of a line of the history that holds this word, after you confirm |
| `hub fav <id>` | Pins a recipe or a script at the top of the picker, as Ctrl+F does inside it; `--remove` takes it off, `hub fav` alone lists your favourites |
| `hub script` | Makes a script of commands you already ran: see [Scripts](#scripts) |
| `hub history --zoxide` | Prints the `zoxide add` lines that teach your frequent folders to zoxide, for you to paste |
| `hub mcp` | On Windows, lets an agent work in a session you watch: `claude mcp add --scope user hub -- hub mcp` ([in French](docs/agents.md#donner-une-session-à-un-agent)) |
| `hub output refused` | Finds a command of your sessions by what it wrote, with its exit code; see [the page in French](docs/sorties.md) |
| `hub go [words]` | Chooses a folder with yazi and zoxide, then prints the `cd` that goes there; `hub go --init pwsh` (or `bash`, `zsh`) prints the script that puts it on Ctrl+O |
| `hub tree` | Shows the folders as a tree, with what git sees as changed; `hub tree --init pwsh` (or `bash`, `zsh`) prints the script that puts it on Ctrl+T, in a pane beside the terminal that places the chosen `cd` or path on the line |
| `hub sessions` | On Windows, shells that go on when their window is closed, found again in their folder after a restart, each with the item of the Brain it is for; from any system, with `--ssh`, sessions in the tmux or Zellij of a server ([in French](docs/sessions.md)) |
| `hub agents` | The Claude Code agents of this computer: which one works, which one waits for you; `--watch` notifies ([in French](docs/agents.md)) |
| `hub waiting` | The commands that wait for you, also at the top of Ctrl+G: proposed by your agents (`hub propose`) or in the Brain's queue ([in French](docs/agents.md#les-commandes-qui-tattendent)) |
| `hub agent-log on` | Also keeps what Claude Code runs by itself; `hub output --agents` shows it ([in French](docs/agents.md#savoir-ce-quun-agent-a-lancé)) |
| `hub wave` | Prints a button for Wave Terminal that opens the picker in a new terminal |
| `hub keys vscode` | Prints the shortcut that gives Ctrl+G back to the shell in the terminal of VS Code; `hub keys windows-terminal` prints a key that opens the picker in a new tab |
| `hub update` | Installs the latest version; `--check` only says whether there is one |
| `hub stats` | Counts the picks per day and per shell, to know whether the tool is of use. `--never` lists the recipes nobody picked, `--prune 90` forgets what is older than 90 days |

`hub <command> --help` gives the options of each command, with examples.

## Scripts

`hub script` shows your last 20 commands. Give their numbers in the order you want (`3 5-7`), keep or refuse the
parameters it proposes, say what the script does, and it is recorded with your recipes. `hub script git` shows only the
commands that hold this word; `--session build` takes those that ran without error in a session.

The script is found again with Ctrl+G, by the word "script" or those of its intent. The hub asks for the parameters and
places every step on the line: you read them, then press Enter. A step that fails stops the rest. `hub script --list`
lists the scripts, `hub edit <id>` changes the steps of one, `hub rm <id>` removes it.

## Settings

These are environment variables, all optional.

| Variable | What it does |
| --- | --- |
| `HUB_LANG` | `fr` puts the help and the messages of `hub` in French; English without it. `hub explain` answers in that language too, or without it in the system's. Only the errors about a mistyped option stay partly in English |
| `HUB_HOME` | The hub's folder, instead of `~/.hub` |
| `HUB_SHELL` | The shell to write for when `--shell` is not given |
| `HUB_BRAIN` | `off`: the picker does not show the Brain's lot in progress |
| `HUB_FOCUS` | `off`: the picker does not show the task in progress in App Focus |
| `HUB_PICKER` | `fzf`, `builtin` (the built-in picker) or `list` (the numbered list) forces the way to choose |
| `HUB_OUTPUT_DAYS` | How many days to keep the output of sessions: 30 without it, `0` keeps nothing |
| `HUB_TEAM_STORES` | Folders of team recipes, read besides yours |
| `HUB_TEAM_COMMANDS` | `1` lets team and project recipes run their `choices_from` command |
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

## Recipes of a project

A project is the git repo of the current folder. The hub takes it into account in two ways:

- **Order.** Among equal matches, what you already picked in this project comes first, then the rest.
- **Its own recipes.** A repo can keep its own in `.hub/`, at its root. They show only in that project, marked
  `@project-name`, and win over another recipe with the same `id`.

```
hub add serve "Start the site" --any "npm run dev" --project
git add .hub
```

`hub edit`, `hub mv` and `hub rm` then change the project's file, which you review and push with git.

Anyone may have written the recipes of a cloned repo. The hub therefore reads them only after `hub project trust`,
which shows them; `hub project ignore` leaves them out. Your answer holds for that folder on this machine, and covers
the recipes that arrive later through `git pull`.

## The lot in progress

The picker shows, under the search, the lot in progress in the [Brain](https://github.com/RoJLD/brain):

```
hub> port▏  4 of 71 · ↑↓ move · Enter choose …
  house: Fix the lamp · Wave s9
```

It is the item the current git branch names (`wi-fix-lamp`, `claude/fix-lamp`), else what is in progress, then the
first wave not closed yet. The hub looks for `notes/graph` in the current repo first, then in your personal Brain, the
one `~/.brain/personal.json` names. It reads these files and never writes there; nothing of them is copied or sent.
In a Brain of more than 60 files the items in progress are not listed: only the branch and the wave count.
`hub lot` shows the same in full, and `HUB_BRAIN=off` takes the line out. Without a Brain, nothing changes.

## Recipes from tldr

[tldr-pages](https://tldr.sh) is a collection of short examples for thousands of commands. `hub tldr tar` downloads the
page of `tar` and makes recipes of it, in French with `HUB_LANG` or `--lang fr` when the page is translated, else in
English. You name the pages one by one, so that the Ctrl+G picker stays short. `hub tldr` alone lists those you took.

- They live in `~/.hub/team/tldr`, apart from yours: `hub sync` does not send them, `hub stats --gate` does not count
  them as added by you, and `hub translate --all` leaves them alone. `hub edit <id>` makes one yours.
- A page says for which system it is, not for which shell. The hub offers a command to PowerShell or cmd only when it
  reads the same there, and only when its program is installed. This is a guess: none is verified, and the picker says
  so.
- The pages are the work of the tldr-pages contributors, under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This repo holds none of them; each imported recipe names
  its page and this licence in its `notes`. Keep them if you pass it on.

## Translating a recipe

`hub translate tail-follow --to cmd` sends the intent and the known spellings to a model, shows its proposal and
asks you to confirm. Nothing is recorded without a "y", and a recorded spelling stays unverified until
`hub verify`. "n" refuses for good: the proposal is noted in `~/.hub/refused.jsonl` and does not come back, except
with `--retry`. Enter leaves it for later.

A proposal is refused outright when it drops a parameter, invents one, looks like a secret, holds invisible
characters, or when the target shell is installed and cannot read it. When it seems to delete, overwrite or kill
something, the hub says so and marks the recipe `danger`; this warning is a guess, not a guarantee. `--dry-run`
prints the proposal and writes nothing.

`hub ask` and `hub explain` go through the same model. A question that seems to hold a secret is not sent to it.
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
A command that names its secret without holding it (`--token $TOKEN`, `{{password}}`) is accepted.
`hub history` drops the lines that seem to hold a secret before counting. The usage log
(`~/.hub/usage.jsonl`) keeps only the date, the recipe's id, the shell and
the name of the git repo the pick was made in.

## Status

- CI runs on Linux, Windows and macOS: the `pytest` suite, then most of the seed recipes for real in bash, Git Bash,
  Windows PowerShell 5.1, PowerShell 7, cmd, zsh and fish. Those seen working there are marked verified, shell by shell.
- `hub check` gives, for each shell, the number of verified recipes.
- CI tries Ctrl+G in a real terminal: bash and zsh on Linux and macOS, fish and Nushell on Linux, PowerShell 5.1 and 7,
  Git Bash (in Windows Terminal and in its own window), cmd with Clink and WSL on Windows. `hub doctor` says what this machine and shell give the hub, and
  which profile loads the key.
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

## Licence

[MIT](LICENSE).
