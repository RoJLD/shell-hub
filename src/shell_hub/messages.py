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
    "with --last, the value is replaced by {{name}} in the command":
        "avec --last, la valeur est remplacée par {{name}} dans la commande",
    "take the last command typed, from the shell's history file":
        "prend la dernière commande tapée, dans l'historique du shell",
    "with --last: the shell it was typed in": "avec --last : le shell où elle a été tapée",
    "with --last: the history file to read": "avec --last : le fichier d'historique à lire",
    "with --last: do not ask to confirm": "avec --last : ne demande pas de confirmer",
    "the only values a parameter takes": "les seules valeurs qu'un paramètre accepte",
    "a command whose lines are offered as values": "une commande dont les lignes sont proposées comme valeurs",
    "the parameter is one path or one address": "le paramètre est un chemin ou une adresse",
    "another name for the recipe": "un autre nom de la recette",
    "a related recipe": "une recette voisine",
    "a program the command calls": "un programme que la commande appelle",
    "validate the stores": "valide les magasins de recettes",
    "open a recipe in your editor; one from the seeds or a team becomes yours":
        "ouvre une recette dans ton éditeur ; une recette de départ ou d'équipe devient la tienne",
    "write recipes (yours by default) as one file to pass on":
        "écrit des recettes (les tiennes par défaut) dans un fichier à transmettre",
    "only the recipes with this tag": "seulement les recettes qui ont cette étiquette",
    "also the recipes of the seeds and of teams": "aussi les recettes de départ et d'équipe",
    "file to write (default: standard output; use this in PowerShell 5.1, whose > is not UTF-8)":
        "fichier à écrire (par défaut : la sortie ; à utiliser dans PowerShell 5.1, dont le > n'est pas en UTF-8)",
    "replace the file when it exists": "remplace le fichier s'il existe",
    "add the recipes of an exported file to your store": "ajoute à ton magasin les recettes d'un fichier exporté",
    "the file, or - for standard input": "le fichier, ou - pour l'entrée standard",
    "take the file's version of a recipe you already have":
        "prend la version du fichier pour une recette que tu as déjà",
    "accept recipes whose values come from a command the hub runs":
        "accepte les recettes dont les valeurs viennent d'une commande que le hub lance",
    "show what would be imported, write nothing": "montre ce qui serait importé, n'écrit rien",
    "rename a recipe, or move it to another file of your store":
        "renomme une recette, ou la déplace dans un autre fichier de ton magasin",
    "file of the store to move it to": "fichier du magasin où la mettre",
    "remove a recipe of yours, or hide one from the seeds or a team":
        "supprime une de tes recettes, ou cache une recette de départ ou d'équipe",
    "show again a hidden recipe": "montre à nouveau une recette cachée",
    "its id or one of its aliases": "son id ou un de ses autres noms",
    "keep your recipes in a private git repo: commit, take, check for secrets, send":
        "garde tes recettes dans un dépôt git privé : enregistre, reçoit, cherche les secrets, envoie",
    "init: make the repo (with --remote, tie it to a remote); status: where it stands":
        "init : crée le dépôt (avec --remote, le relie à un dépôt distant) ; status : où il en est",
    "with init: the address of an empty private repo, or of yours":
        "avec init : l'adresse d'un dépôt privé vide, ou du tien",
    "send although something looks like a secret": "envoie même si quelque chose ressemble à un secret",
    "send although anyone can read the remote": "envoie même si tout le monde peut lire le dépôt distant",
    "what this machine and shell give the hub; changes nothing":
        "ce que la machine et le shell offrent au hub ; ne change rien",
    "search recipes; prints each match with this shell's spelling":
        "cherche des recettes ; imprime chacune avec son écriture pour ce shell",
    "also recipes this shell cannot run, or whose program is not installed":
        "aussi les recettes que ce shell ne peut pas lancer, ou dont le programme n'est pas installé",
    "sort a history file: commands worth keeping, places, tool noise; writes nothing":
        "trie un historique : commandes à garder, dossiers, lignes des outils ; n'écrit rien",
    "how many commands to show": "nombre de commandes à montrer",
    "score: often and still in use (default); count: most often; recent: last used first":
        "score : fréquentes et encore utilisées (par défaut) ; count : les plus fréquentes ; "
        "recent : les dernières utilisées d'abord",
    "read only the last LINES of the file": "ne lit que les LINES dernières lignes du fichier",
    "how many folders to show": "nombre de dossiers à montrer",
    "show the lines left out as written by tools": "montre les lignes écartées car écrites par des outils",
    "make your store, and take out the seed copies an older hub left in it":
        "crée ton magasin, et retire les copies des recettes de départ laissées par un ancien hub",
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
    "every recipe with no spelling for this shell": "toutes les recettes sans écriture pour ce shell",
    "forget what was refused before, and ask again": "oublie ce qui a été refusé avant, et redemande",
    "ask a model for a new recipe, then confirm":
        "demande à un modèle une nouvelle recette, puis fait confirmer",
    "what the command must do, in your words": "ce que la commande doit faire, avec tes mots",
    "a shell to write for, repeatable (default: yours, bash, pwsh and cmd)":
        "un shell pour lequel écrire, répétable (par défaut : le tien, bash, pwsh et cmd)",
    "forget what was refused before for the same words": "oublie ce qui a été refusé avant pour les mêmes mots",
    "print the recipe, record nothing": "imprime la recette, n'enregistre rien",
    "ask a model what a command does, option by option":
        "demande à un modèle ce que fait une commande, option par option",
    "a command between quotes, a recipe id, or - to read it from stdin":
        "une commande entre guillemets, l'id d'une recette, ou - pour lire l'entrée",
    "the shell it is written for (default: yours)": "le shell pour lequel elle est écrite (par défaut : le tien)",
    "install the latest version of hub": "installe la dernière version de hub",
    "only say whether there is one, and how to install it": "dit seulement s'il y en a une, et comment l'installer",
    "install this package instead of the latest": "installe ce paquet au lieu de la dernière version",
    # Comments of the examples
    "is there a newer version": "y a-t-il une version plus récente",
    "install it, then run hub init once": "l'installer, puis lancer hub init une fois",
    "one command per shell, recorded after a yes": "une commande par shell, enregistrée après un oui",
    "a command seen somewhere": "une commande vue quelque part",
    "a recipe": "une recette",
    "everything cmd lacks, answered one by one": "tout ce qui manque à cmd, une réponse à la fois",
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
    "the first time, and once after an upgrade from 0.3 or older":
        "la première fois, et une fois après une mise à jour depuis la 0.3 ou avant",
    "the last command typed, where 8080 becomes a parameter":
        "la dernière commande tapée, où 8080 devient un paramètre",
    "in $VISUAL or $EDITOR": "dans $VISUAL ou $EDITOR",
    "your recipes about git, in one file": "tes recettes sur git, dans un fichier",
    "read what a file holds before taking it": "lire ce que contient un fichier avant de le prendre",
    "a new id": "un nouvel id",
    "another file of your store": "un autre fichier de ton magasin",
    "yours is removed, a seed is hidden": "la tienne est supprimée, une recette de départ est cachée",
    "the first time, with an empty private repo": "la première fois, avec un dépôt privé vide",
    "then, on each machine": "ensuite, sur chaque machine",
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
        ("hub add who-listens \"See what listens on a port\" --last -p port=8080",
         "the last command typed, where 8080 becomes a parameter"),
    ),
    "ask": (("hub ask \"Count the lines of every Python file\"", "one command per shell, recorded after a yes"),),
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
    "edit": (("hub edit port-listen", "in $VISUAL or $EDITOR"),),
    "explain": (
        ("hub explain 'tar -xzf archive.tar.gz -C /tmp'", "a command seen somewhere"),
        ("hub explain port-listen", "a recipe"),
    ),
    "export": (("hub export --tag git -o git-recipes.yaml", "your recipes about git, in one file"),),
    "import": (("hub import git-recipes.yaml --dry-run", "read what a file holds before taking it"),),
    "init": (("hub init", "the first time, and once after an upgrade from 0.3 or older"),),
    "missing": (("hub missing --shell cmd", "what cmd cannot do yet"),),
    "mv": (
        ("hub mv port-listen who-listens", "a new id"),
        ("hub mv who-listens --file network", "another file of your store"),
    ),
    "rm": (
        ("hub rm port-listen", "yours is removed, a seed is hidden"),
        ("hub rm --undo port-listen", "show again a hidden recipe"),
    ),
    "sync": (
        ("hub sync init --remote git@example.com:me/recipes.git", "the first time, with an empty private repo"),
        ("hub sync", "then, on each machine"),
    ),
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
        ("hub translate --all --to cmd", "everything cmd lacks, answered one by one"),
    ),
    "update": (
        ("hub update --check", "is there a newer version"),
        ("hub update", "install it, then run hub init once"),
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
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
                    and node.args[0].value not in FRENCH):
                out.append(f"{path.relative_to(package).as_posix()}:{node.lineno}: {node.args[0].value}")
    return out


if __name__ == "__main__":
    print("\n".join(untranslated()) or "every text has its French")
