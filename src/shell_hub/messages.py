"""What the hub says, in English or in French, and the examples shown by `--help`.

The language is the one named by `HUB_LANG` (`en` or `fr`); without it, English.

A text is written in English where it is used and looked up here:

    print(t("added {id} to {path}", id=recipe.id, path=path))

The English text is the key. A text with no French is shown in English, so a command can use `t` before its
French exists. `python -m shell_hub.messages` lists the texts passed to `t` that have no French yet.
"""

from __future__ import annotations

import argparse
import ast
import os
from pathlib import Path

LANGUAGES = ("en", "fr")

FRENCH = {
    # The parser itself
    "One memory of favourite commands for every shell.": "Une mémoire de commandes favorites pour tous les shells.",
    "usage: ": "usage : ",
    "positional arguments": "arguments",
    "options": "options",
    "show this help message and exit": "affiche cette aide et s'arrête",
    "show program's version number and exit": "affiche la version et s'arrête",
    "Examples:": "Exemples :",
    # Help of the commands and of their options
    "add a recipe to the store": "ajoute une recette au magasin",
    "the command deletes or overwrites": "la commande supprime ou écrase",
    "file of the store to add to (default: local.yaml)": "fichier du magasin où l'ajouter (par défaut : local.yaml)",
    "add even when a variant looks like a secret": "ajoute même si une écriture ressemble à un secret",
    "validate the store": "valide le magasin de recettes",
    "what this machine and shell give the hub; changes nothing":
        "ce que la machine et le shell offrent au hub ; ne change rien",
    "search recipes; prints each match with this shell's spelling":
        "cherche des recettes ; imprime chacune avec son écriture pour ce shell",
    "also recipes this shell cannot run": "aussi les recettes que ce shell ne peut pas lancer",
    "sort a history file: commands worth keeping, places, tool noise; writes nothing":
        "trie un historique : commandes à garder, dossiers, lignes des outils ; n'écrit rien",
    "how many commands to show": "nombre de commandes à montrer",
    "score: often and still in use (default); count: most often; recent: last used first":
        "score : fréquentes et encore utilisées (par défaut) ; count : les plus fréquentes ; "
        "recent : les dernières utilisées d'abord",
    "read only the last LINES of the file": "ne lit que les LINES dernières lignes du fichier",
    "how many folders to show": "nombre de dossiers à montrer",
    "show the lines left out as written by tools": "montre les lignes écartées car écrites par des outils",
    "write the seed recipes into the store (never overwrites)":
        "écrit les recettes de départ dans le magasin (n'écrase jamais)",
    "write the seed files again from this version; your other files are left alone, "
    "a seed file that differs is kept beside it as .bak":
        "réécrit les fichiers de départ depuis cette version ; tes autres fichiers ne sont pas touchés, "
        "un fichier de départ qui diffère est gardé à côté en .bak",
    "recipes with no spelling for a shell": "recettes sans écriture pour un shell",
    "choose a recipe and print its command (used by the Ctrl+G binding)":
        "choisit une recette et imprime sa commande (utilisé par Ctrl+G)",
    "what to search (default: $HUB_QUERY)": "ce qu'il faut chercher (par défaut : $HUB_QUERY)",
    "print the key binding script of a shell": "imprime le script du raccourci clavier d'un shell",
    "one recipe, every spelling; with --shell or -p, the command alone":
        "une recette, toutes ses écritures ; avec --shell ou -p, la commande seule",
    "how often the picker is used": "combien de fois le choix est utilisé",
    "ask a model for a recipe's spelling in another shell, then confirm":
        "demande à un modèle l'écriture pour un autre shell, puis fait confirmer",
    "anthropic, or a command that reads stdin (default: $HUB_TRANSLATOR)":
        "anthropic, ou une commande qui lit son entrée (par défaut : $HUB_TRANSLATOR)",
    "propose again for a shell that has a spelling": "propose à nouveau pour un shell qui a déjà une écriture",
    "print the proposal, record nothing": "imprime la proposition, n'enregistre rien",
    "record that a recipe works in a shell": "note qu'une recette marche dans un shell",
    # Comments of the examples
    "one spelling per shell, one parameter with a default":
        "une écriture par shell, un paramètre avec une valeur par défaut",
    "a command that is the same everywhere": "une commande identique partout",
    "exits with 1 when a recipe has a problem": "sort avec 1 quand une recette a un problème",
    "from cmd, which the hub cannot detect": "depuis cmd, que le hub ne détecte pas",
    "every word must match; accents and case do not count":
        "chaque mot doit correspondre ; accents et casse ne comptent pas",
    "every recipe, even with no spelling for this shell": "toutes les recettes, même sans écriture pour ce shell",
    "what you still use, from the last 2000 lines": "ce que tu utilises encore, dans les 2000 dernières lignes",
    "another file, most typed first": "un autre fichier, les plus tapées d'abord",
    "the first time": "la première fois",
    "after an upgrade": "après une mise à jour",
    "what cmd cannot do yet": "ce que cmd ne sait pas encore faire",
    "the choice, without the key binding": "le choix, sans le raccourci clavier",
    "for ~/.bashrc": "pour ~/.bashrc",
    "every spelling": "toutes les écritures",
    "the command alone, filled in": "la commande seule, remplie",
    "picks per day and the most picked recipes": "les choix par jour et les recettes les plus choisies",
    "see a proposal without recording it": "voir une proposition sans l'enregistrer",
    "with a local model": "avec un modèle local",
    "after seeing it work": "après l'avoir vue marcher",
    "take the mark back": "retirer la marque",
}

# command -> (command line, what it shows). A command that sets its own `epilog` keeps it.
EXAMPLES = {
    "add": (
        ("hub add count-files \"Count the files of a folder\" --bash 'ls -A {{path}} | wc -l' "
         "--pwsh '(Get-ChildItem -Force {{path}}).Count' -p path=. -t files",
         "one spelling per shell, one parameter with a default"),
        ("hub add docker-prune \"Remove what Docker no longer uses\" --any 'docker system prune' --danger",
         "a command that is the same everywhere"),
    ),
    "check": (("hub check", "exits with 1 when a recipe has a problem"),),
    "doctor": (("hub doctor --shell cmd", "from cmd, which the hub cannot detect"),),
    "find": (
        ("hub find port", "every word must match; accents and case do not count"),
        ("hub find --all docker", "every recipe, even with no spelling for this shell"),
    ),
    "history": (
        ("hub history --recent 2000", "what you still use, from the last 2000 lines"),
        ("hub history --file old_history.txt --sort count", "another file, most typed first"),
    ),
    "init": (("hub init", "the first time"), ("hub init --refresh", "after an upgrade")),
    "missing": (("hub missing --shell cmd", "what cmd cannot do yet"),),
    "pick": (("hub pick --shell bash --query port", "the choice, without the key binding"),),
    "shell-init": (("eval \"$(hub shell-init bash)\"", "for ~/.bashrc"),),
    "show": (
        ("hub show port-listen", "every spelling"),
        ("hub show port-listen --shell pwsh -p port=3000", "the command alone, filled in"),
    ),
    "stats": (("hub stats", "picks per day and the most picked recipes"),),
    "translate": (
        ("hub translate tail-follow --to cmd --dry-run", "see a proposal without recording it"),
        ("hub translate tail-follow --to cmd --with 'ollama run mistral'", "with a local model"),
    ),
    "verify": (
        ("hub verify port-listen --shell bash", "after seeing it work"),
        ("hub verify port-listen --shell bash --undo", "take the mark back"),
    ),
}


def language() -> str:
    """`fr` when HUB_LANG names French (`fr`, `fr_FR.UTF-8`, `FR`), else `en`."""
    chosen = os.environ.get("HUB_LANG", "").strip().lower().replace("-", "_")
    code = chosen.partition(".")[0].partition("_")[0]
    return code if code in LANGUAGES else "en"


def t(text: str, **values: object) -> str:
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
                    and isinstance(node.args[0], ast.Constant) and node.args[0].value not in FRENCH):
                out.append(f"{path.relative_to(package).as_posix()}:{node.lineno}: {node.args[0].value}")
    return out


if __name__ == "__main__":
    print("\n".join(untranslated()) or "every text has its French")
