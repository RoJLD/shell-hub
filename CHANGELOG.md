# Changelog

The version lives in `src/shell_hub/__init__.py` and goes up with every change merged into `main` that a user
can see, so that `hub --version` tells which one is installed. Entries are gathered from `changes/` by
`python tools/release.py <version>`.

## 0.6.0 (2026-12-26)

- A search that no recipe answers is remembered from every picker (numbered list, built-in picker, fzf), as it
  stood when the picker closed. Not when a recipe exists and only its program is missing.
- `hub find` remembers a search that finds nothing, so that `hub stats` can show the recipes still to write.
- `hub add --last` reads the history of every shell that `hub history` knows, fish and Nushell included.
- `HUB_LANG=fr` now puts every message of the hub in French, not only the help: results, questions, errors and the picker.

## 0.5.0 (2026-12-26)

- `hub history --add [WORD...]` turns a line of your history into a recipe: it proposes the parts that change (address,
  path, port...) as parameters, you keep, rename or refuse each one, and nothing is recorded without your yes.
- `hub history` reads fish, Nushell (text and SQLite) and cmd with Clink, and commands typed on several lines. Where
  the shell writes dates (zsh, fish, Nushell, bash with `HISTTIMEFORMAT`), age is in days and `--since DAYS` works.
- `hub history --zoxide` prints the lines that teach your frequent folders to zoxide. It runs nothing.
- `hub stats` counts by shell; `--never` lists the recipes nobody picked, `--empty` the searches that found nothing,
  `--gate` tells where gate G1 stands (30 days, one pick a day, 20 recipes added).
- The usage log starts a new file past 512 KB and keeps the last three; `hub stats --prune DAYS` forgets older entries.
- `HUB_LANG=fr` puts the help of `hub` and of every command in French. The other messages stay in English for now.
- `hub <command> --help` says what the command does and gives examples.
- An English README, a guide to write a recipe and a troubleshooting page (both guides in French).

## 0.4.1 (2026-12-26)

- Ctrl+G without fzf opens a built-in picker: the list narrows while you type, the arrows move, Enter chooses,
  Esc cancels, Tab shows where the recipe was checked and its note. `HUB_PICKER=list` brings back the numbered
  list, `HUB_PICKER=builtin` uses the built-in picker even when fzf is installed. On Windows it needs a real
  console (Windows Terminal, the PowerShell window); in Git Bash the numbered list is kept.
- The picker shows `✓` for a recipe checked in this shell, `!` for one that deletes or overwrites, and its tags.
- bash: at the picker's questions, what you type is shown again and Enter is taken. bash left the terminal raw
  while the key binding ran.
- Ctrl+G is now tested in a real terminal for bash, zsh and PowerShell 7.
- A parameter with choices shows them numbered: type the number or the value. A fixed list asks again for a
  value it does not hold; a list a command produced still takes any value.
- A recipe is found by its alias in the picker and in `hub find`.
- When nothing matches but a recipe would if its program were installed, the picker names that program.
- bash 3, the one macOS ships, cannot bind Ctrl+G: loading the binding now says so instead of binding a key
  that does nothing. zsh, the default shell of macOS, is not concerned.

## 0.4.0 (2026-12-26)

- A parameter of a recipe can list the only values it takes, `choices: [debug, info]`, or name a command whose lines
  are offered as values, `choices_from: "git branch --format=%(refname:short)"`. That command is started without a
  shell, and the one of a team recipe only if `HUB_TEAM_COMMANDS=1`. `hub check` reports a wrong description.
- Several stores are read together, and the first that knows an id wins: yours (`~/.hub/recipes`), those of teams
  (each folder of `~/.hub/team/`, then `HUB_TEAM_STORES`), and the seeds.
- The seeds are read from the installed package: an upgrade brings the new ones by itself. After the upgrade, run
  `hub init` once: it takes out the copies an older version made, keeps what you had changed or verified, and leaves
  the old file as `.bak`. `hub init --refresh` is no longer needed.
- `hub verify` on a seed or a team recipe writes a mark in `~/.hub/marks.yaml`, not a copy of the recipe.
- `hub edit`, `hub rm` and `hub mv`. Editing a seed makes it yours; removing one hides it (`hub rm --undo`).
- `hub add --last` makes a recipe of the last command typed, and `-p port=8080` turns that value into a parameter.
  `hub add` also takes `--choices`, `--choices-from`, `--quote`, `--alias`, `--see-also` and `--needs`.
- `hub export` and `hub import` pass a set of recipes on as one file. An import replaces nothing unasked.
- `hub sync` keeps your store in a private git repo: it commits, takes, looks for secrets in the files and in the
  commits about to leave, and sends. It refuses a repo that anyone can read. Only the recipes and the marks leave.
- Recipes can have a spelling for one system (`bash@macos`), the programs they need (`needs`), other names (`aliases`)
  and related recipes (`see_also`). `hub find` leaves out a recipe whose program is not installed (`--all` shows it).
- Recipe files carry a format number. Older files are still read, and are rewritten the next time the hub changes them.
- 60 seed recipes instead of 37, with spellings for Nushell, fish and macOS where they differ.
- A recipe file that is not in UTF-8 is named, with what to do, instead of stopping on a Python error.
- `hub translate --all --to <shell>` asks a model for every spelling this shell lacks, then shows them one by one:
  yes, no, later or quit.
- `hub ask "what I want to do"` asks a model for a new recipe, one command per shell, and records it after a yes.
- `hub explain "<command>"`, or `hub explain <id>`, says what a command does piece by piece, and names the options the
  explanation leaves out. The answer is in the language of the system; `HUB_LANG` changes it.
- A proposal is read by its shell when that shell is installed (bash, zsh, fish, PowerShell, Nushell), without being
  run, and refused when the shell cannot read it. It is refused too when it holds characters a terminal does not show.
- A proposal that seems to delete, overwrite or kill is announced, and recording it marks the recipe as dangerous.
- A refused proposal is kept in `~/.hub/refused.jsonl` and not proposed again; `--retry` forgets the refusals. At the
  question of `hub translate`, `n` refuses for good and Enter only leaves it for later.
- A question that looks like it holds a secret is not sent to the model.
- Small local models give up less often: the question holds an example, and asks for a longer command before `NONE`.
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
