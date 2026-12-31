"""What the hub says, in English or in French, and the examples shown by `--help`.

The language is the one named by `HUB_LANG` (`en` or `fr`); without it, English.

A text is written in English where it is used and looked up here:

    print(t("added {id} to {path}", id=recipe.id, path=path))

The English text is the key; the French is in french.py. A text with no French is shown in English, so a command can use `t` before its
French exists. `python -m shell_hub.messages` lists the texts passed to `t` that have no French yet.
"""

from __future__ import annotations

import argparse
import ast
import os
from pathlib import Path

from .french import FRENCH

LANGUAGES = ("en", "fr")

# command -> (command line, what it shows). A command that sets its own `epilog` keeps it.
EXAMPLES = {
    "add": (
        ("hub add count-files \"Count the files of a folder\" --bash 'ls -A {{path}} | wc -l' "
         "--pwsh '(Get-ChildItem -Force {{path}}).Count' -p path=. -t files",
         "one spelling per shell, one parameter with a default"),
        ("hub add docker-prune \"Remove what Docker no longer uses\" --any 'docker system prune' --danger",
         "a command that is the same everywhere"),
        ("hub add who-listens \"See what listens on a port\" --last -p port=8080",
         "the last command typed, where 8080 becomes a parameter"),
        ("hub add serve \"Start the site\" --any 'npm run dev' --project", "kept in the current git repo, for it alone"),
    ),
    "agents": (
        ("hub agents", "those that wait for you come first"),
        ("hub agents --watch", "in a corner of the screen, with a notification when one waits"),
        ("hub agents --json", "for a dashboard or a script"),
    ),
    "ask": (("hub ask \"Count the lines of every Python file\"", "one command per shell, recorded after a yes"),),
    "check": (("hub check", "exits with 1 when a recipe has a problem"),),
    "doctor": (("hub doctor --shell cmd", "from cmd, which the hub cannot detect"),),
    "fav": (
        ("hub fav port-listen", "Ctrl+F does the same on the selected line of the picker"),
        ("hub fav --remove port-listen", "back among the others"),
    ),
    "script": (
        ("hub script", "choose among the last commands you ran"),
        ("hub script git --top 50", "among the last 50 that hold git"),
        ("hub script --session build", "what ran without error in this session"),
    ),
    "find": (
        ("hub find port", "every word must match; accents and case do not count"),
        ("hub find --all docker", "every recipe, even with no spelling for this shell"),
    ),
    "history": (
        ("hub history --recent 2000", "what you still use, from the last 2000 lines"),
        ("hub history --file old_history.txt --sort count", "another file, most typed first"),
        ("hub history --add docker", "make a recipe of a line that holds docker"),
    ),
    "edit": (("hub edit port-listen", "in $VISUAL or $EDITOR"),),
    "explain": (
        ("hub explain 'tar -xzf archive.tar.gz -C /tmp'", "a command seen somewhere"),
        ("hub explain port-listen", "a recipe"),
    ),
    "export": (("hub export --tag git -o git-recipes.yaml", "your recipes about git, in one file"),),
    "go": (
        ("hub go", "browse from this folder"),
        ("hub go shell hub", "start in the folder zoxide knows by these words"),
        ("eval \"$(hub go --init bash)\"", "Ctrl+O, for ~/.bashrc"),
    ),
    "import": (("hub import git-recipes.yaml --dry-run", "read what a file holds before taking it"),),
    "init": (("hub init", "the first time, and once after an upgrade from 0.3 or older"),),
    "keys": (
        ("hub keys windows-terminal", "a key that opens the picker in a new tab"),
        ("hub keys vscode", "Ctrl+G for the shell, not for VS Code"),
    ),
    "missing": (("hub missing --shell cmd", "what cmd cannot do yet"),),
    "mv": (
        ("hub mv port-listen who-listens", "a new id"),
        ("hub mv who-listens --file network", "another file of your store"),
    ),
    "rm": (
        ("hub rm port-listen", "yours is removed, a seed is hidden"),
        ("hub rm --undo port-listen", "show again a hidden recipe"),
    ),
    "mcp": (
        ("hub mcp", "started by the agent; for Claude Code: claude mcp add --scope user hub -- hub mcp"),
    ),
    "propose": (
        ("hub propose 'git push origin fix-lamp' --why 'tests are green'", "it waits in Ctrl+G; nothing is run"),
    ),
    "waiting": (
        ("hub waiting", "what waits, from the agents and the Brain"),
        ("hub waiting refuse 3fa2c1", "no to a proposed command"),
    ),
    "output": (
        ("hub output", "the latest commands of your sessions, with their exit code"),
        ("hub output refused 5432", "where was that error, in a command or in what it wrote"),
        ("hub output --failed --since 1", "what failed in the last day"),
        ("hub output --show 42", "everything command 42 wrote"),
    ),
    "sync": (
        ("hub sync init --remote git@example.com:me/recipes.git", "the first time, with an empty private repo"),
        ("hub sync", "then, on each machine"),
    ),
    "pick": (("hub pick --shell bash --query port", "the choice, without the key binding"),),
    "project": (
        ("hub project", "what this git repo keeps, and what you pick in it"),
        ("hub project trust", "read its recipes, then use them"),
    ),
    "sessions": (
        ("hub sessions open", "a session named after this folder, in the shell you are in"),
        ("hub sessions open build --shell bash", "Git Bash, under a name you choose"),
        ("hub sessions open notes -- vim notes.md", "a program instead of a shell"),
        ("hub sessions open build --ssh me@server", "on a server, in its tmux or Zellij"),
        ("hub sessions", "what runs, and what a restart stopped"),
        ("hub sessions close build", "end it for good"),
    ),
    "shell-init": (("eval \"$(hub shell-init bash)\"", "for ~/.bashrc"),),
    "shift": (
        ("hub shift show move-db.md", "what a sheet holds, before you play it"),
        ("hub shift start move-db.md", "then Ctrl+G gives each command"),
        ("hub shift", "where you are"),
    ),
    "show": (
        ("hub show port-listen", "every spelling"),
        ("hub show port-listen --shell pwsh -p port=3000", "the command alone, filled in"),
    ),
    "stats": (
        ("hub stats", "picks per day and the most picked recipes"),
        ("hub stats --never", "the recipes that serve no one"),
    ),
    "translate": (
        ("hub translate tail-follow --to cmd --dry-run", "see a proposal without recording it"),
        ("hub translate tail-follow --to cmd --with 'ollama run mistral'", "with a local model"),
        ("hub translate --all --to cmd", "everything cmd lacks, answered one by one"),
    ),
    "tldr": (
        ("hub tldr tar git-commit --dry-run", "read what two pages would bring"),
        ("hub tldr tar --lang fr", "the French page, the English one where there is none"),
        ("hub tldr", "the pages imported so far"),
    ),
    "update": (
        ("hub update --check", "is there a newer version"),
        ("hub update", "install it, then run hub init once"),
    ),
    "verify": (
        ("hub verify port-listen --shell bash", "after seeing it work"),
        ("hub verify port-listen --shell bash --undo", "take the mark back"),
    ),
    "wave": (("hub wave", "what to paste after wsh editconfig widgets.json"),),
}


def language() -> str:
    """`fr` when HUB_LANG names French (`fr`, `fr_FR.UTF-8`, `FR`), else `en`."""
    chosen = os.environ.get("HUB_LANG", "").strip().lower().replace("-", "_")
    code = chosen.partition(".")[0].partition("_")[0]
    return code if code in LANGUAGES else "en"


def t(text: str, /, **values: object) -> str:
    """The text in the language in use, its `{name}` filled in."""
    if language() == "fr":
        text = FRENCH.get(text, text)
    return text.format(**values) if values else text


class HelpFormatter(argparse.RawDescriptionHelpFormatter):
    """Keeps the lines of the examples, and says `usage:` in the language in use."""

    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, t("usage: ") if prefix is None else prefix)


def _examples(name: str) -> str | None:
    if name not in EXAMPLES:
        return None
    lines = [t("Examples:")]
    for command, comment in EXAMPLES[name]:
        lines += [f"  # {t(comment)}", f"  {command}"]
    return "\n".join(lines)


def dress(parser: argparse.ArgumentParser) -> None:
    """Put the help of every command in the language in use, with its description and its examples."""
    parser.formatter_class = HelpFormatter
    if parser.description:
        parser.description = t(parser.description)
    for group in parser._action_groups:
        if group.title:
            group.title = t(group.title)
    for action in parser._actions:
        if action.help and action.help is not argparse.SUPPRESS:
            action.help = t(action.help)
        if not isinstance(action, argparse._SubParsersAction):
            continue
        summaries = {}
        for listed in action._choices_actions:
            listed.help = t(listed.help) if listed.help else listed.help
            summaries[listed.dest] = listed.help
        for name, command in action.choices.items():
            command.description = command.description or summaries.get(name)
            command.epilog = command.epilog or _examples(name)
            dress(command)


def untranslated(package: Path | None = None) -> list[str]:
    """The texts passed to `t` in the package that have no French, as `file:line: text`."""
    package = package or Path(__file__).parent
    out = []
    for path in sorted(package.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t" and node.args
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
                    and node.args[0].value not in FRENCH):
                out.append(f"{path.relative_to(package).as_posix()}:{node.lineno}: {node.args[0].value}")
    return out


if __name__ == "__main__":
    print("\n".join(untranslated()) or "every text has its French")
