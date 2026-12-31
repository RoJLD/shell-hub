# Changelog

The version lives in `src/shell_hub/__init__.py` and goes up with every change merged into `main` that a user
can see, so that `hub --version` tells which one is installed. Entries are gathered from `changes/` by
`python tools/release.py <version>`.

## 0.12.0 (2026-12-31)

- Ctrl+G shows first the commands that wait for you: those your agents propose, with their reason, and those of the Brain's queue. One goes on your line, in its folder; you still press Enter. The selection starts on your recipes, below them.
- `hub propose "<command>" --why "<reason>"`, and `propose_command` in `hub mcp`: an agent leaves you a command. Ctrl+X in the picker refuses it.
- `hub waiting` lists what waits. The Brain's queue is read behind the picker, at most every ten minutes, so Ctrl+G opens at once.
- Ctrl+G shows the commands of the task in progress in App Focus above the recipes. `HUB_FOCUS=off` takes them out.
- `hub shift start <sheet>` plays a planned series of commands (a « quart »), written in the format of
  `brain shift check`: Ctrl+G gives one command at a time with the proof expected, asks for it before the next one, and
  stops at the first that is not there. The hub runs nothing.
- Ctrl+T opens a pane beside the terminal with the folders as a tree and what git sees as changed, once the line for
  `tree.ps1`, `tree.bash` or `tree.zsh` is in the profile. It follows the shell; Enter there places the `cd` or the path
  on the line, never run. See `docs/dossiers-et-wave.md`.
- `hub tree --here` draws the same tree in the terminal it is run in.
- `hub fav <id>` pins a recipe at the top of the picker, and Ctrl+F does it on the selected line; `hub fav` lists your
  favourites. `hub sync` takes them to your other machines.
- `hub script` makes a script of commands you already ran, taken from the history of the shell or, with `--session`, from
  a session: choose them by number, keep the parameters it proposes, and find the script again with Ctrl+G. A step that
  fails stops the rest. `hub script --list` lists them.
- A file that holds a script is in format 3. An older hub refuses it and asks to be updated: with `hub sync`, update every
  machine first.

## 0.11.0 (2026-12-30)

- `hub mcp` lets an agent work in a session you watch, on Windows: it opens a window, runs commands there and reads what
  they wrote. For Claude Code: `claude mcp add --scope user hub -- hub mcp`. It types only in the sessions an agent
  opened, and only while a window shows them.
- `hub sessions --json` says which agent opened a session, in `agent`.
- A session of `hub sessions` can say which item of the Brain it is for: the one its git branch names, or the one chosen
  with `hub sessions open --lot ITEM` or `hub sessions lot NAME --set ITEM`. The list shows the item and how much waits
  for you on it; `hub sessions lot` shows each pending decision, its recommended option and the command that answers it.
- `hub sessions --json` gives this in `lot`, with the reference that App Focus uses, `brain:<project>:<item>`.
- `hub agent-log on` keeps the commands Claude Code runs by itself, with their exit code and output; `hub agent-log off`
  stops it.
- `hub output --agents` shows what agents ran. `hub output` alone shows only what you ran.

## 0.10.0 (2026-12-30)

- A new terminal no longer starts the hub: `hub init` writes the scripts of Ctrl+G and Ctrl+O in `~/.hub/shell`, and the
  profile reads them there. Run `hub init`, then replace the line of your profile by the one it shows; `hub doctor` says
  when a profile still has the slower line, which goes on working. After an upgrade, the first Ctrl+G or Ctrl+O brings
  the scripts up to date.
- Every command starts faster: the hub loads the command you name, no longer all of them.

## 0.9.0 (2026-12-29)

- A session goes on recording its commands for `hub output` when a busy disk, or another session, holds the file of the
  outputs for more than five seconds. It used to stop until the session was closed.
- `hub sessions --json` gives the sessions to another program, without their keys. The Brain's cockpit reads it, with
  `hub agents --json`, to show sessions and agents in one tab: see `docs/agents.md`.

## 0.8.0 (2026-12-29)

- The picker shows the lot in progress in the [Brain](https://github.com/RoJLD/brain): the item the current git branch
  names, or what is in progress, then the current wave. It reads the Brain's files and writes nothing.
- `hub lot` shows it in full. `HUB_BRAIN=off` takes the line out of the picker.
- `hub tldr tar git-commit` makes recipes of the tldr pages you name, in French or in English; `--dry-run` shows them,
  `--remove` takes them away, and `hub tldr` alone lists the pages imported. They live in `~/.hub/team/tldr`, apart from
  your own recipes, and do not count in `hub stats --gate`. The pages come from tldr-pages, under CC BY 4.0: each
  recipe names its page and that licence.
- `hub keys vscode` prints the shortcut that gives Ctrl+G back to the shell in the terminal of VS Code, which keeps it
  for its recent folders; those move to Ctrl+Alt+G.
- `hub keys windows-terminal` prints a key, Ctrl+Shift+G, that opens the picker in a new PowerShell tab, for when the
  current one is busy. Both only print: nothing is written in your settings.
- `hub output` finds a command of your sessions by what it wrote, with its exit code, its folder and its whole output.
- What sessions write is kept 30 days on this computer, without the lines that seem to hold a secret. `HUB_OUTPUT_DAYS`
  changes that time, 0 keeps nothing, and `hub output --forget` erases.
- `hub sessions open` opens a shell that goes on when its window is closed, on Windows: PowerShell 5.1 and 7, Git Bash,
  WSL, or any program. The same command finds it again from another window; F12 leaves it.
- `hub sessions` lists them, `detach`, `rename` and `close` act on them.
- After a restart of Windows, `hub sessions open <name>` starts the session again with the same shell, in the folder and
  the Python virtual environment it was in. See `docs/sessions.md`, also for who may reach a session.
- `hub agents` lists the Claude Code agents of this computer, those that wait for you first, with what they ask, their
  project and the command that leads to them. `--json` gives the same to another program.
- `hub agents --watch` keeps the list on the screen, and shows a notification when an agent begins to wait.
- `hub sessions open build --ssh me@server` opens a session on a server, in its tmux or Zellij, or finds it again. It works
  from Windows, Linux and macOS, and nothing of the hub is installed on the server.
- `hub sessions list --ssh me@server` lists the tmux and Zellij sessions of a server.
- On Windows, a session whose connection was cut stays in `hub sessions`; `hub sessions open <name>` connects again.
- On Windows, joining tmux on a server no longer types `61;6;7;21...` in its shell, as a plain `ssh` can.

## 0.7.0 (2026-12-28)

- The picker remembers the last value given to each parameter of a recipe and offers it: Enter repeats it.
  Kept in `values.json` of the hub's home; a value that looks like a secret is not kept.
- Search forgives a slip of the keyboard (`dokcer` finds docker) and knows words that mean the same in French
  and in English (`delete folder` finds « Supprimer un dossier »). The exact word still ranks first.
- `hub pick --copy`, and Ctrl+Y in the built-in picker, copy the command to the clipboard instead of placing it
  on the line (clip.exe, pbcopy, wl-copy, xclip or xsel; under WSL, the clipboard of Windows).
- A command of several lines reaches the line whole in every shell, without a stray carriage return under
  Git Bash.
- Ctrl+G for fish (`hub shell-init fish | source`) and for Nushell (`hub shell-init nu`), both run in a real
  terminal by the tests.
- Ctrl+G for cmd.exe with Clink (`hub shell-init clink`), run in cmd on Windows by a CI job.
- In Git Bash's own window, Ctrl+G no longer starts fzf, which cannot read keys there and waited for ever:
  the built-in picker or the numbered list is used. `HUB_PICKER=fzf` still forces fzf.
- `hub` alone shows the help. Ctrl+C, a reader that leaves early (`hub find | head`), a full disk or a store that
  cannot be written end with one line or none, not with a traceback.
- An unknown id names the ids close to it, and `hub find` says when nothing matches, and how many recipes `--all`
  would show.
- `hub add` marks a command that deletes, overwrites or kills as dangerous by itself, and says so; `--no-danger` when it
  is wrong. `hub history --add` recognises more of them.
- `hub init` starts with the shell in use, then shows the shells found here (fish, Nushell and
  Clink too), and says when the Ctrl+G line is already in the profile. `hub doctor` says which profile loads it, and which picker is used without `fzf`.
- `hub sync` no longer takes the help of a parameter named `token` for a secret.
- In the window of Git Bash (mintty), Ctrl+G and every question of the hub no longer wait for ever without showing
  anything.
- `HUB_SHELL` with an unknown name is refused, and `hub history --recent` takes a number above 0 only.
- shell-hub is under the MIT licence.
- `hub go` opens yazi, and prints the `cd` to the folder you leave it in. With words, it starts in the folder zoxide
  knows by them; without yazi, zoxide's folders are a numbered list. `hub go --init pwsh` (or `bash`, `zsh`) puts it
  on Ctrl+O, which writes the `cd` on the line and never runs it. A line that names no folder is left as it is.
- `hub wave` prints a button for Wave Terminal: it opens a new PowerShell on the picker, and the chosen command waits
  on its first line. It writes nothing: paste it after `wsh editconfig widgets.json`.
- A git repo can keep its own recipes in `.hub/`: `hub add ... --project` writes one there. They show only in that
  project, marked `@name`, and win over a recipe of the same id. `hub edit`, `mv` and `rm` change the project's file.
- The recipes of a repo are read only after `hub project trust`, which shows them; `hub project ignore` leaves them
  out. Their `choices_from` command is not run unless `HUB_TEAM_COMMANDS` is `1`.
- In a git repo, the picker and `hub find` put first, among equal matches, what you already picked in that repo. The
  usage log now keeps the name of the repo beside each pick; `hub project` shows it.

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
