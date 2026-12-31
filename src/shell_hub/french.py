"""The French of what the hub says: English text -> French text. See messages.py for how it is used."""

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
    "the command deletes or overwrites (default: guessed)": "la commande supprime ou écrase (par défaut : deviné)",
    "keep it in the current git repo (.hub/), for this project only":
        "la garde dans le dépôt git courant (.hub/), pour ce projet seulement",
    "file of the store to add to (default: local.yaml, or recipes.yaml with --project)":
        "fichier du magasin où l'ajouter (par défaut : local.yaml, ou recipes.yaml avec --project)",
    "the recipes kept in the current git repo, and what you pick there":
        "les recettes gardées dans le dépôt git courant, et ce que tu y choisis",
    "trust: show the recipes of this repo and read them from now on; ignore: leave them out":
        "trust : montre les recettes de ce dépôt et les lit désormais ; ignore : les laisse de côté",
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
    "sort a history file: commands worth keeping, places, tool noise":
        "trie un historique : commandes à garder, dossiers, lignes des outils",
    "how often the picker is used, for what, and what it lacks":
        "combien de fois le choix est utilisé, pour quoi, et ce qui lui manque",
    "choose a line (holding every WORD) and make it a recipe, after you confirm":
        "choisit une ligne (contenant chaque WORD) et en fait une recette, après confirmation",
    "print the lines that teach your frequent folders to zoxide; runs nothing":
        "imprime les lignes qui apprennent tes dossiers fréquents à zoxide ; ne lance rien",
    "only the last DAYS, when the shell writes dates":
        "seulement les DAYS derniers jours, quand le shell écrit des dates",
    "only what was done in this shell": "seulement ce qui a été fait dans ce shell",
    "how many recipes to show for each shell": "nombre de recettes à montrer pour chaque shell",
    "the report of gate G1: 30 days, picks a day, recipes added":
        "le rapport de la porte G1 : 30 jours, choix par jour, recettes ajoutées",
    "the recipes nobody picked": "les recettes que personne n'a choisies",
    "the searches that found nothing": "les recherches sans résultat",
    "forget what is older than DAYS days (0: everything)": "oublie ce qui a plus de DAYS jours (0 : tout)",
    "make a recipe of a line that holds docker": "faire une recette d'une ligne qui contient docker",
    "the recipes that serve no one": "les recettes qui ne servent à personne",
    "choose a folder in yazi or among those zoxide knows, and print the cd that goes there":
        "choisit un dossier dans yazi ou parmi ceux que zoxide connaît, et imprime le cd qui y mène",
    "start in the folder zoxide knows by these words (default: $HUB_QUERY, else this folder)":
        "part du dossier que zoxide connaît par ces mots (par défaut : $HUB_QUERY, sinon le dossier courant)",
    "print the script that puts this on Ctrl+O": "imprime le script qui met ce choix sur Ctrl+O",
    "print the Wave Terminal button that opens the picker; writes nothing":
        "imprime le bouton de Wave Terminal qui ouvre le choix ; n'écrit rien",
    "print the key of the hub for Windows Terminal or VS Code; writes nothing":
        "imprime la touche du hub pour Windows Terminal ou VS Code ; n'écrit rien",
    "a key that opens the picker in a new tab": "une touche qui ouvre le choix dans un nouvel onglet",
    "Ctrl+G for the shell, not for VS Code": "Ctrl+G pour le shell, pas pour VS Code",
    "print the script this button runs in the new terminal":
        "imprime le script que ce bouton lance dans le nouveau terminal",
    # Comments of the examples
    "Ctrl+F does the same on the selected line of the picker": "Ctrl+F fait de même sur la ligne choisie du sélecteur",
    "back among the others": "de retour parmi les autres",
    "choose among the last commands you ran": "choisir parmi les dernières commandes lancées",
    "among the last 50 that hold git": "parmi les 50 dernières qui contiennent git",
    "what ran without error in this session": "ce qui a tourné sans erreur dans cette session",
    "browse from this folder": "parcourir depuis le dossier courant",
    "start in the folder zoxide knows by these words": "partir du dossier que zoxide connaît par ces mots",
    "Ctrl+O, for ~/.bashrc": "Ctrl+O, pour ~/.bashrc",
    "what to paste after wsh editconfig widgets.json": "ce qu'il faut coller après wsh editconfig widgets.json",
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
    "kept in the current git repo, for it alone": "gardée dans le dépôt git courant, pour lui seul",
    "what this git repo keeps, and what you pick in it": "ce que ce dépôt git garde, et ce que tu y choisis",
    "read its recipes, then use them": "lire ses recettes, puis s'en servir",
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
    # Labels of hub doctor
    "installed with": "installé avec",
    "store": "magasin",
    "store check": "contrôle du magasin",
    "terminal": "terminal",
    "stdin is a terminal": "entrée au clavier",
    "translator": "traducteur",
    "picks recorded": "choix enregistrés",
    # Constants: the help line of the picker, the head of the file hub edit opens
    "↑↓ move · Enter choose · Ctrl+F favourite · Ctrl+Y copy · Tab details · Esc cancel":
        "↑↓ déplacer · Entrée choisir · Ctrl+F favori · Ctrl+Y copier · Tab détails · Échap annuler",
    "hub: copied to the clipboard: {command}": "hub : copié dans le presse-papiers : {command}",
    "hub: no program to reach the clipboard here; the command goes on the line instead":
        "hub : aucun programme pour atteindre le presse-papiers ici ; la commande va sur la ligne",
    "copy the command to the clipboard instead of printing it for the line":
        "copier la commande dans le presse-papiers au lieu de l'écrire pour la ligne",
    "# Save and close to record the recipe. Leave it as it is to change nothing.\n":
        "# Sauve et ferme pour enregistrer la recette. Laisse-la telle quelle pour ne rien changer.\n",
    # ask
    "the model found no command for this": "le modèle n'a pas trouvé de commande pour cela",
    "the model's answer is not the JSON that was asked for: try again, or another translator":
        "la réponse du modèle n'est pas le JSON demandé : réessaie, ou prends un autre traducteur",
    "{shell}: its parameters are not those of the other spellings: {command}":
        "{shell} : ses paramètres ne sont pas ceux des autres écritures : {command}",
    "no usable spelling: {reasons}": "aucune écriture utilisable : {reasons}",
    "{shell}: no spelling proposed": "{shell} : aucune écriture proposée",
    "for {shells}": "une recette pour {shells}",
    "added {id} to {path}; run it, then `hub verify {id}`": "{id} ajoutée à {path} ; lance-la, puis `hub verify {id}`",
    "say in a few words what the command must do": "dis en quelques mots ce que la commande doit faire",
    "hub: already in the store: {id}: {intent}": "hub: déjà dans le magasin : {id} : {intent}",
    "hub: left out, {line}": "hub: écarté, {line}",
    "nothing recorded: these commands will not be proposed again":
        "rien d'enregistré : ces commandes ne seront plus proposées",
    "nothing recorded": "rien d'enregistré",
    "  marked as dangerous: deletes, overwrites or kills":
        "  marquée comme dangereuse : supprime, écrase ou arrête quelque chose",
    "default {default}": "par défaut {default}",
    "hub> record this recipe, not verified? [y]es, [n]o and never again, [Enter] later: ":
        "hub> enregistrer cette recette, non vérifiée ? [o]ui, [n]on et plus jamais, [Entrée] plus tard : ",
    "(none)": "(aucune)",
    # common
    "no recipe with id {name}": "aucune recette avec l'id {name}",
    "no recipe in {folder}: run `hub init` first": "aucune recette dans {folder} : lance d'abord `hub init`",
    "-p expects name=value, got {pair}": "-p attend nom=valeur, et a reçu {pair}",
    # add
    "added {id} to {path}": "{id} ajoutée à {path}",
    "no history file found for {shell}: pass --history-file, or the command with --{shell}":
        "aucun fichier d'historique trouvé pour {shell} : passe --history-file, ou la commande avec --{shell}",
    "{path}: no command there": "{path} : aucune commande dans ce fichier",
    "the last command looks like it holds a secret: add it by hand with a {{parameter}} instead":
        "la dernière commande semble contenir un secret : ajoute-la à la main, avec un {{parameter}} à la place",
    "last command in {path}:": "dernière commande dans {path} :",
    "nothing added": "rien d'ajouté",
    "a variant looks like it holds a secret: replace it with a {{parameter}}, or pass --force":
        "une écriture semble contenir un secret : remplace-le par un {{parameter}}, ou passe --force",
    "{id} already comes from {store}: `hub edit {id}` makes your version of it":
        "{id} vient déjà de {store} : `hub edit {id}` en fait ta version",
    "hub: not that one? {shell} may write its history only when it closes: run `{command}`, then this again":
        "hub: ce n'est pas la bonne ? {shell} n'écrit parfois son historique qu'à la fermeture : lance `{command}`, "
        "puis recommence",
    "hub> make a recipe of it? [y/N] ": "hub> en faire une recette ? [o/N] ",
    "--last gives the {shell} spelling: leave out --{shell}": "--last donne l'écriture pour {shell} : retire --{shell}",
    "--project writes in the git repo of the current folder, and there is none here":
        "--project écrit dans le dépôt git du dossier courant, et il n'y en a pas ici",
    "this project already has recipes you have not accepted: run `hub project trust` first":
        "ce projet a déjà des recettes que tu n'as pas acceptées : lance d'abord `hub project trust`",
    "{id} is already a recipe of this project: `hub edit {id}` changes it":
        "{id} est déjà une recette de ce projet : `hub edit {id}` la modifie",
    "this recipe looks like it holds a secret, and the project's repo would share it: replace it with a "
    "{{parameter}}, or pass --force":
        "cette recette semble contenir un secret, et le dépôt du projet le partagerait : remplace-le par un "
        "{{parameter}}, ou passe --force",
    # check
    "{file}: {id}: see_also names {other}, which does not exist":
        "{file} : {id} : see_also nomme {other}, qui n'existe pas",
    "{recipes} recipes, {problems} problems ({origin}; yours are in {folder})":
        "{recipes} recettes, {problems} problèmes ({origin} ; les tiennes sont dans {folder})",
    "  {shell}: {runnable} runnable, {verified} verified": "  {shell} : {runnable} utilisables, {verified} vérifiées",
    "{count} recipes of your store are copies of seeds, which upgrades cannot reach: run `hub init`":
        "{count} recettes de ton magasin sont des copies de recettes de départ, que les mises à jour n'atteignent pas "
        ": lance `hub init`",
    # doctor
    "{folder}: {recipes} recipes, {runnable} for {shell}, {verified} verified":
        "{folder} : {recipes} recettes, {runnable} pour {shell}, {verified} vérifiées",
    "not found: the numbered list is used": "introuvable : la liste numérotée est utilisée",
    "not found: the built-in picker is used": "introuvable : le sélecteur intégré est utilisé",
    "loaded by {files}": "chargé par {files}",
    "not found in {profile}: add {line}": "absent de {profile} : ajoute {line}",
    "HUB_SHELL is {shell}: use one of {shells}": "HUB_SHELL vaut {shell} : utilise l'un de ceux-ci, {shells}",
    ". Close to it: {names}": ". Proches : {names}",
    "nothing matches « {query} » for {shell}": "rien ne correspond à « {query} » pour {shell}",
    "; --all shows {count} for other shells": " ; --all en montre {count} pour d'autres shells",
    "{text} is not a number above 0": "{text} n'est pas un nombre au-dessus de 0",
    "marked as dangerous, since it seems to do this: {effects}. If not: add it with --no-danger":
        "marquée dangereuse, car elle semble faire ceci : {effects}. Sinon, ajoute-la avec --no-danger",
    "\nCtrl+G opens the picker once this line is in the profile of your shell, from the next terminal on:":
        "\nCtrl+G ouvre le sélecteur une fois cette ligne dans le profil de ton shell, dès le prochain terminal :",
    "{shell}, once: {line}": "{shell}, une seule fois : {line}",
    "needs Clink, then once: {line}": "demande Clink, puis une seule fois : {line}",
    "(already there)": "(déjà en place)",
    "(in place of the line with `hub shell-init`, which starts the hub in each new terminal)":
        "(à la place de la ligne avec `hub shell-init`, qui lance le hub à chaque nouveau terminal)",
    "faster: run `hub init`, then in {profile} replace the line with `hub shell-init` by {line}":
        "plus rapide : lance `hub init`, puis dans {profile} remplace la ligne avec `hub shell-init` par {line}",
    "opened directly": "ouvert directement",
    "not opened: stdin and stderr are used": "pas ouvert : l'entrée et la sortie d'erreur sont utilisées",
    "yes": "oui",
    "no": "non",
    "ok": "ok",
    "{problems} problems: run `hub check`": "{problems} problèmes : lance `hub check`",
    "unreadable: {exc}": "illisible : {exc}",
    "none: set HUB_TRANSLATOR": "aucun : règle HUB_TRANSLATOR",
    "(detected)": "(détecté)",
    # edit
    "no editor found: set EDITOR": "aucun éditeur trouvé : règle EDITOR",
    "one recipe expected, {count} found": "une seule recette attendue, {count} trouvées",
    "nothing changed (an editor that opens a window needs its wait option, such as `code --wait`)":
        "rien n'a changé (un éditeur qui ouvre une fenêtre a besoin de son option d'attente, comme `code --wait`)",
    "the spelling changed: no longer verified in {mark}": "l'écriture a changé : elle n'est plus vérifiée dans {mark}",
    "{id} recorded in {path}": "{id} enregistrée dans {path}",
    "{id} recorded in {path}: your version now wins over the one from {store}":
        "{id} enregistrée dans {path} : ta version passe maintenant devant celle de {store}",
    "editor not found: {name}": "éditeur introuvable : {name}",
    "the editor ended with code {code}: nothing recorded, your text is in {draft}":
        "l'éditeur s'est terminé avec le code {code} : rien d'enregistré, ton texte est dans {draft}",
    "hub> edit again? [Y/n] ": "hub> modifier à nouveau ? [O/n] ",
    "nothing recorded, your text is in {draft}": "rien d'enregistré, ton texte est dans {draft}",
    # explain
    "nothing to explain": "rien à expliquer",
    "to explain this command": "expliquer cette commande",
    "the model gave no explanation": "le modèle n'a pas donné d'explication",
    "hub: the explanation says nothing of {left}": "hub: l'explication ne dit rien de {left}",
    "hub: careful: this command holds characters a terminal does not show":
        "hub: attention : cette commande contient des caractères qu'un terminal n'affiche pas",
    "hub: careful: this command {effects}": "hub: attention : cette commande {effects}",
    "{id} has no spelling for {shell}": "{id} n'a pas d'écriture pour {shell}",
    # export
    "no recipe to export: name some, or pass --all to take those of the seeds and teams too":
        "aucune recette à exporter : nommes-en, ou passe --all pour prendre aussi celles de départ et d'équipe",
    "{count} recipes written to {path}": "{count} recettes écrites dans {path}",
    "{path} is already there: pass --force to replace it": "{path} existe déjà : passe --force pour le remplacer",
    # find
    "{count} more need a program not found here ({tools}): --all shows them":
        "{count} autres demandent un programme absent d'ici ({tools}) : --all les montre",
    "(no spelling for {shell})": "(pas d'écriture pour {shell})",
    # tree and its pane
    "the folders as a tree, with what git sees as changed; on Ctrl+T, in a pane beside":
        "les dossiers en arborescence, avec ce que git voit modifié ; sur Ctrl+T, dans un volet à côté",
    "where to start (default: this folder)": "où commencer (par défaut : ce dossier)",
    "draw it in this terminal, as without the key": "la dessine dans ce terminal, comme sans la touche",
    "print the script that puts this on Ctrl+T": "imprime le script qui met cela sur Ctrl+T",
    "{folder} is not a folder": "{folder} n'est pas un dossier",
    "no way to open a pane from this terminal: run `hub tree --here` in another one beside it, or use tmux":
        "aucun moyen d'ouvrir un volet depuis ce terminal : lance `hub tree --here` dans un autre à côté, "
        "ou sers-toi de tmux",
    "the pane did not open: {exc}": "le volet ne s'est pas ouvert : {exc}",
    "the tree cannot be drawn in this terminal: {exc}":
        "l'arborescence ne peut pas s'afficher dans ce terminal : {exc}",
    "this name holds characters a terminal would obey": "ce nom contient des caractères qu'un terminal exécuterait",
    "copied: {text}": "copié : {text}",
    "no clipboard here: {text}": "pas de presse-papiers ici : {text}",
    "Ctrl+T in the terminal puts it\non the line": "Ctrl+T dans le terminal\nl'écrit sur la ligne",
    "↑↓ ←→ move · Enter to the line": "↑↓ ←→ bouger · Entrée choisir",
    "m changed only · q close": "m modifiés seuls · q fermer",
    "{count} changed": "{count} modifiés",
    "nothing changed": "rien de modifié",
    "not a git repo": "pas un dépôt git",
    "changed only": "modifiés seuls",
    # go
    "yazi cannot open in the window of Git Bash: use Git Bash in Windows Terminal":
        "yazi ne peut pas s'ouvrir dans la fenêtre de Git Bash : utilise Git Bash dans Windows Terminal",
    "no terminal to open yazi in ({exc})": "pas de terminal où ouvrir yazi ({exc})",
    "yazi did not start: {exc}": "yazi n'a pas démarré : {exc}",
    "yazi ended with code {code}": "yazi s'est arrêté avec le code {code}",
    "hub go needs yazi, to browse, or zoxide, for the folders you use: "
    "https://yazi-rs.github.io/docs/installation, https://github.com/ajeetdsouza/zoxide":
        "hub go demande yazi, pour parcourir, ou zoxide, pour les dossiers que tu utilises : "
        "https://yazi-rs.github.io/docs/installation, https://github.com/ajeetdsouza/zoxide",
    "only zoxide can find a folder from words, and it is not installed; without words, yazi opens here":
        "seul zoxide peut trouver un dossier à partir de mots, et il n'est pas installé ; sans mots, yazi s'ouvre ici",
    "zoxide knows no folder for « {words} »": "zoxide ne connaît aucun dossier pour « {words} »",
    "zoxide knows no folder yet: see hub history --zoxide":
        "zoxide ne connaît encore aucun dossier : vois hub history --zoxide",
    # history
    "today": "aujourd'hui",
    "hub> number (1-{last}), empty to cancel: ": "hub> numéro (1-{last}), vide pour annuler : ",
    "What it does, in a few words: ": "Ce qu'elle fait, en quelques mots : ",
    "id [{proposed}]: ": "id [{proposed}] : ",
    "hub> record this recipe, not verified? [y/N] ": "hub> enregistrer cette recette, non vérifiée ? [o/N] ",
    "added {id} to {path}; once seen to work: hub verify {id} --shell {shell}":
        "{id} ajoutée à {path} ; une fois vue marcher : hub verify {id} --shell {shell}",
    "{count} folders, {skipped} left out (relative, or not on this machine). Nothing was run: paste these lines to "
    "teach them to zoxide (0.9.8 or later)":
        "{count} dossiers, {skipped} écartés (relatifs, ou absents de cette machine). Rien n'a été lancé : colle ces "
        "lignes pour les apprendre à zoxide (0.9.8 ou plus récent)",
    "Commands, sorted by {sort} (= already a recipe)": "Commandes, triées par {sort} (= déjà une recette)",
    "the last {total} lines": "les {total} dernières lignes",
    "{total} lines": "{total} lignes",
    "{lines} of the last {days:g} days": "{lines} des {days:g} derniers jours",
    "{lines} read from {path}, {dropped} dropped as possible secrets; nothing was written":
        "{lines} lues dans {path}, {dropped} écartées comme secrets possibles ; rien n'a été écrit",
    "1 day ago": "il y a 1 jour",
    "{days} days ago": "il y a {days} jours",
    "Parts that may change. Enter keeps the name, another word renames it, - leaves the text as it is.":
        "Les parties qui peuvent changer. Entrée garde le nom, un autre mot le change, - laisse le texte tel quel.",
    "hub: no line of this history is left to add": "hub: aucune ligne de cet historique ne reste à ajouter",
    "     … {count} more: hub history --add WORDS narrows":
        "     … {count} de plus : hub history --add MOTS réduit la liste",
    "hub: nothing recorded: a recipe needs its intent":
        "hub: rien d'enregistré : une recette a besoin de son intention",
    "Does it delete or overwrite? [Y/n] ": "Supprime-t-elle ou écrase-t-elle quelque chose ? [O/n] ",
    "Does it delete or overwrite? [y/N] ": "Supprime-t-elle ou écrase-t-elle quelque chose ? [o/N] ",
    "the intent looks like it holds a secret": "l'intention semble contenir un secret",
    "{id}: id must be lowercase letters, digits and dashes":
        "{id} : l'id ne prend que des minuscules sans accent, des chiffres et des tirets",
    "{id} already exists: choose another id": "{id} existe déjà : choisis un autre id",
    " (cmd keeps none without Clink)": " (cmd n'en garde pas sans Clink)",
    "no history file found for {shell}{why}: pass --file":
        "aucun fichier d'historique trouvé pour {shell}{why} : passe --file",
    "just now": "à l'instant",
    "{lines} lines ago": "il y a {lines} lignes",
    "        last used {age}": "        dernière utilisation : {age}",
    "\nPlaces: {moves} moves to {places} folders. A jump tool serves these better than a recipe: see hub history "
    "--zoxide.":
        "\nDossiers : {moves} déplacements vers {places} dossiers. Un outil de saut leur va mieux qu'une recette : "
        "vois hub history --zoxide.",
    "\nLeft out: {lines} lines that an editor, an agent or a virtual environment writes by itself.":
        "\nÉcarté : {lines} lignes qu'un éditeur, un agent ou un environnement virtuel écrit de lui-même.",
    "none typed at least {count} times": "aucune tapée au moins {count} fois",
    "  a name is lowercase letters, digits and _":
        "  un nom ne prend que des minuscules sans accent, des chiffres et _",
    "(deletes or overwrites)": "(supprime ou écrase)",
    "  {name} is already used": "  {name} est déjà pris",
    "{path}: not a Nushell history that can be read ({exc})":
        "{path} : ce n'est pas un historique Nushell lisible ({exc})",
    "{path} has no dates: use --recent LINES instead": "{path} n'a pas de dates : utilise plutôt --recent LINES",
    # import
    "{path}: no recipe there": "{path} : aucune recette dans ce fichier",
    "{id:<24} left out: {store} already has it (--replace to take this one)":
        "{id:<24} écartée : {store} l'a déjà (--replace pour prendre celle-ci)",
    "{taken} recipes would be imported, {skipped} left out; none is verified here yet":
        "{taken} recettes seraient importées, {skipped} écartées ; aucune n'est encore vérifiée ici",
    "{taken} recipes imported, {skipped} left out; none is verified here yet":
        "{taken} recettes importées, {skipped} écartées ; aucune n'est encore vérifiée ici",
    "standard input": "entrée standard",
    "these recipes make the hub run a command to offer values; read them, then pass --allow-commands: ":
        "ces recettes font lancer une commande au hub pour proposer des valeurs ; lis-les, puis passe "
        "--allow-commands : ",
    "nothing imported: ": "rien d'importé : ",
    "(danger: deletes or overwrites)": "(danger : supprime ou écrase)",
    # init
    "{name}: {count} copies of seed recipes taken out, {kept} recipes of yours kept; the file as it was is {backup}":
        "{name} : {count} copies de recettes de départ retirées, {kept} recettes à toi gardées ; le fichier d'origine "
        "est {backup}",
    "{folder}: your recipes; the {count} seed recipes are read from the installed hub":
        "{folder} : tes recettes ; les {count} recettes de départ sont lues dans le hub installé",
    "keep it in a private git repo:   hub sync init --remote <address>":
        "dans un dépôt git privé :   hub sync init --remote <adresse>",
    "left as it is: {exc}": "laissé tel quel : {exc}",
    # missing
    "{count} recipes have no spelling for {shell}": "{count} recettes n'ont pas d'écriture pour {shell}",
    "{id:<24} {intent}  (has: {variants})": "{id:<24} {intent}  (a : {variants})",
    # mv
    "{new_id} is in {path}": "{new_id} est dans {path}",
    "give a new id, or --file to move the recipe to another file":
        "donne un nouvel id, ou --file pour changer la recette de fichier",
    "{old_id} comes from {store}: {new_id} is your copy of it, and {old_id} is hidden":
        "{old_id} vient de {store} : {new_id} en est ta copie, et {old_id} est cachée",
    # pick
    "hub: nothing matches « {query} » for {shell}": "hub: rien ne correspond à « {query} » pour {shell}",
    "     … {count} more: type more words to narrow":
        "     … {count} de plus : tape d'autres mots pour réduire la liste",
    "hub: {id} would match, but {tools} is not installed here":
        "hub: {id} conviendrait, mais {tools} n'est pas installé ici",
    "     … {count} more: type the value": "     … {count} de plus : tape la valeur",
    " number or value": " numéro ou valeur",
    " number, or any value": " numéro, ou toute autre valeur",
    "hub: {name} needs a value": "hub: {name} a besoin d'une valeur",
    "hub: {name} takes one of: {values}": "hub: {name} prend une de ces valeurs : {values}",
    "hub: this command deletes or overwrites: read it before you press Enter":
        "hub: cette commande supprime ou écrase : lis-la avant d'appuyer sur Entrée",
    "hub: note: nobody has checked this one in {shell} yet. If it works: hub verify {id} --shell {shell}":
        "hub: note : personne n'a encore vérifié celle-ci dans {shell}. Si elle marche : hub verify {id} --shell "
        "{shell}",
    # project
    "hub: this project has its own recipes, not read yet: `hub project trust` shows and accepts them, "
    "`hub project ignore` ends this message":
        "hub: ce projet a ses propres recettes, pas encore lues : `hub project trust` les montre et les accepte, "
        "`hub project ignore` arrête ce message",
    "project   {name} ({folder})": "projet    {name} ({folder})",
    "recipes   none of its own: hub add <id> \"<intent>\" ... --project":
        "recettes  aucune à lui : hub add <id> \"<intention>\" ... --project",
    "recipes   {count} in {folder}, {state}": "recettes  {count} dans {folder}, {state}",
    "read": "lues",
    "not read: hub project trust": "pas lues : hub project trust",
    "ignored": "ignorées",
    "picked    {count} times here": "choix     {count} faits ici",
    "not in a git repo: a project is the repo of the current folder":
        "pas dans un dépôt git : un projet est le dépôt du dossier courant",
    "this project has no recipes of its own": "ce projet n'a pas de recettes à lui",
    "{folder}: ignored; `hub project trust` changes that": "{folder} : ignoré ; `hub project trust` change cela",
    "{count} recipes of {folder} are now read when you are in this project; `hub project ignore` stops that":
        "{count} recettes de {folder} sont désormais lues quand tu es dans ce projet ; `hub project ignore` arrête cela",
    # rm
    "{id} comes from {store}: no longer shown; `hub rm --undo {id}` brings it back":
        "{id} vient de {store} : elle n'est plus montrée ; `hub rm --undo {id}` la remet",
    "{id}: back": "{id} : remise",
    "removed {id} from {path}": "{id} supprimée de {path}",
    "{id} is not a recipe you set aside": "{id} n'est pas une recette que tu as cachée",
    "the one from {store} is back in its place: run `hub rm {id}` again to hide it":
        "celle de {store} reprend sa place : relance `hub rm {id}` pour la cacher",
    # show
    "param {name}: default {default}": "paramètre {name} : par défaut {default}",
    ", one of {values}": ", une valeur parmi {values}",
    ", values offered by `{command}`": ", valeurs proposées par `{command}`",
    "also called: {aliases}": "autres noms : {aliases}",
    "tags: {tags}": "étiquettes : {tags}",
    "\ndanger: deletes or overwrites": "\ndanger : supprime ou écrase",
    "\nsee also:": "\nvoir aussi :",
    "from: {store}, in place of the one from {others}": "origine : {store}, à la place de celle de {others}",
    "from: {store}": "origine : {store}",
    "needs in {key}: {tools}": "demande, pour {key} : {tools}",
    "needs: {tools}": "demande : {tools}",
    "\n[{key}] nothing on this system": "\n[{key}] rien sur ce système",
    "verified in {shells}": "vérifiée dans {shells}",
    "not verified": "non vérifiée",
    # stats
    "Gate G1, over {days} days": "Porte G1, sur {days} jours",
    "  picks a day     {average:.2f}  (needs {needed:g})  {picks} picks":
        "  choix par jour        {average:.2f}  (il en faut {needed:g})  {picks} choix",
    "  days with use   {used} of {span}": "  jours d'utilisation   {used} sur {span}",
    "  recipes added   {added}  (needs {needed})  yours, not the seeds":
        "  recettes ajoutées     {added}  (il en faut {needed})  les tiennes, pas celles de départ",
    "{count} searches found nothing: each may be a recipe to add":
        "{count} recherches n'ont rien trouvé : chacune est peut-être une recette à ajouter",
    "\n{never} recipes never picked (--never), {empty} searches found nothing (--empty)":
        "\n{never} recettes jamais choisies (--never), {empty} recherches sans résultat (--empty)",
    "  days measured   {span} of {total}, since {day}": "  jours mesurés         {span} sur {total}, depuis le {day}",
    "  days measured   {span} of {total}, they start with the first pick":
        "  jours mesurés         {span} sur {total}, ils commencent au premier choix",
    "too early to decide: {days} days left to measure": "trop tôt pour décider : encore {days} jours à mesurer",
    "{count} recipes never picked in {shell}": "{count} recettes jamais choisies dans {shell}",
    "{count} recipes never picked": "{count} recettes jamais choisies",
    "no search without a result recorded": "aucune recherche sans résultat enregistrée",
    "{count} entries older than {days} days forgotten": "{count} entrées de plus de {days} jours oubliées",
    "{picks} picks over {days} days with use, first {first}, last {last}":
        "{picks} choix sur {days} jours d'utilisation, premier le {first}, dernier le {last}",
    "{average:.1f} picks per day of use": "{average:.1f} choix par jour d'utilisation",
    "G1 holds": "G1 est atteinte",
    "G1 does not hold": "G1 n'est pas atteinte",
    "--prune expects a number of days, 0 to forget everything":
        "--prune attend un nombre de jours, 0 pour tout oublier",
    "no pick recorded yet in {shell}": "aucun choix enregistré pour l'instant dans {shell}",
    "no pick recorded yet": "aucun choix enregistré pour l'instant",
    "\n{shell}: {count} picks": "\n{shell} : {count} choix",
    # sync
    "repo      {folder} ({branch})": "dépôt      {folder} ({branch})",
    "remote    {address}": "distant    {address}",
    "changed   {count} files not committed": "modifié    {count} fichiers pas encore enregistrés",
    "{count} commits sent; {recipes} recipes of yours": "{count} commits envoyés ; {recipes} recettes à toi",
    "git is not installed": "git n'est pas installé",
    "git {command}: {answer}": "git {command} : {answer}",
    "If it is not one: hub sync --not-secret": "Si ce n'en est pas un : hub sync --not-secret",
    "{folder}: now a git repo": "{folder} : c'est maintenant un dépôt git",
    "this machine and the remote both changed {files}: nothing was changed here. Settle it with: git -C \"{home}\" "
    "pull --rebase":
        "cette machine et le dépôt distant ont tous deux modifié {files} : rien n'a été changé ici. Règle-le avec : "
        "git -C \"{home}\" pull --rebase",
    "to send   {ahead} commits; to take {behind}, as of the last sync":
        "à envoyer  {ahead} commits ; à recevoir {behind}, d'après la dernière synchronisation",
    "{folder} is not a git repo yet: run `hub sync init --remote <address>`":
        "{folder} n'est pas encore un dépôt git : lance `hub sync init --remote <adresse>`",
    "a merge is under way in {folder}: finish it with git first":
        "une fusion est en cours dans {folder} : termine-la d'abord avec git",
    "committed": "enregistré",
    "nothing new to commit": "rien de nouveau à enregistrer",
    "no remote: kept on this machine only (hub sync init --remote <address>)":
        "pas de dépôt distant : gardé sur cette machine seulement (hub sync init --remote <adresse>)",
    "nothing sent: anyone can read this remote without signing in. Make it private, or pass --public if you want your "
    "recipes read by all":
        "rien d'envoyé : tout le monde peut lire ce dépôt distant sans se connecter. Rends-le privé, ou passe "
        "--public si tu veux que tous lisent tes recettes",
    "{path}: recipe {id}": "{path} : recette {id}",
    "not an address: {remote}": "ce n'est pas une adresse : {remote}",
    "--remote goes with init: hub sync init --remote <address>":
        "--remote va avec init : hub sync init --remote <adresse>",
    "Replace it with a {{parameter}} (hub edit), then sync again.":
        "Remplace-le par un {{parameter}} (hub edit), puis relance hub sync.",
    "It is in the history, even if the file no longer has it. These commits have not left this machine:\nto make one "
    "clean commit of them, git -C \"{home}\" {command}, then sync again.":
        "Il est dans l'historique de git, même si le fichier ne l'a plus. Ces commits n'ont pas quitté cette machine "
        ":\npour en faire un seul commit propre, git -C \"{home}\" {command}, puis relance hub sync.",
    "commit {commit}: {name}": "commit {commit} : {name}",
    "none: hub sync init --remote <address>": "aucun : hub sync init --remote <adresse>",
    "{name}: line {number}": "{name} : ligne {number}",
    "nothing sent, this looks like a secret:": "rien d'envoyé, ceci ressemble à un secret :",
    "the store": "le magasin",
    # tldr
    "make recipes of the tldr pages you name": "fait des recettes des pages tldr que tu nommes",
    "a command, or a subcommand as git-commit; none lists the imported pages":
        "une commande, ou une sous-commande comme git-commit ; sans rien, liste les pages importées",
    "language of the pages (default: the one of the hub)": "langue des pages (par défaut : celle du hub)",
    "remove the recipes of these pages": "retire les recettes de ces pages",
    "read what two pages would bring": "lire ce que deux pages apporteraient",
    "the French page, the English one where there is none": "la page française, ou l'anglaise quand il n'y en a pas",
    "the pages imported so far": "les pages déjà importées",
    "{name}: not the name of a tldr page": "{name} : pas le nom d'une page tldr",
    "cannot read the tldr pages: {url} answered {code}": "impossible de lire les pages tldr : {url} a répondu {code}",
    "cannot read the tldr pages: {exc}": "impossible de lire les pages tldr : {exc}",
    "Adapted from tldr-pages, by its contributors, CC BY 4.0 ({license}): {page}":
        "Adaptée de tldr-pages, par ses contributeurs, CC BY 4.0 ({license}) : {page}",
    "{count} tldr pages imported, in {folder}": "{count} pages tldr importées, dans {folder}",
    "no tldr page imported yet: `hub tldr tar` takes the one of tar":
        "aucune page tldr importée : `hub tldr tar` prend celle de tar",
    "{page}: removed": "{page} : retirée",
    "{page}: not imported": "{page} : pas importée",
    "name at least one page": "nomme au moins une page",
    "{page}: no such tldr page (the page of a subcommand is written git-commit)":
        "{page} : pas de page tldr à ce nom (celle d'une sous-commande s'écrit git-commit)",
    "{page}: {count} examples left out, the hub cannot hold them as commands":
        "{page} : {count} exemples écartés, le hub ne peut pas les garder comme commandes",
    "{page}: this page sends to {others}": "{page} : cette page renvoie à {others}",
    "{count} recipes would be imported": "{count} recettes seraient importées",
    "{count} recipes imported; none is verified here yet":
        "{count} recettes importées ; aucune n'est encore vérifiée ici",
    "From tldr-pages, by its contributors, under CC BY 4.0: {url}":
        "Tirées de tldr-pages, par ses contributeurs, sous CC BY 4.0 : {url}",
    # translate
    "  [{target}] proposed:": "  [{target}] proposition :",
    "[y]es, [n]o and never again, [Enter] later": "[o]ui, [n]on et plus jamais, [Entrée] plus tard",
    "hub> record this spelling, not verified? {choices}: ":
        "hub> enregistrer cette écriture, non vérifiée ? {choices} : ",
    "{id}: {target} spelling recorded; run it, then `hub verify {id} --shell {target}`":
        "{id} : écriture pour {target} enregistrée ; lance-la, puis `hub verify {id} --shell {target}`",
    "hub: asking {translator} for {count} {target} spellings...":
        "hub: demande de {count} écritures pour {target} à {translator}...",
    "{yes} recorded, {no} refused, {rejected} without a usable proposal, {later} left for later":
        "{yes} enregistrées, {no} refusées, {rejected} sans proposition utilisable, {later} laissées pour plus tard",
    "  the recipe is not marked as dangerous yet: recording this spelling marks it":
        "  la recette n'est pas encore marquée comme dangereuse : enregistrer cette écriture la marque",
    ", [q]uit": ", [q]uitter",
    "{id} already has a {target} spelling: pass --replace to propose another":
        "{id} a déjà une écriture pour {target} : passe --replace pour en proposer une autre",
    "hub: {count} left out: {translator} found no equivalent before (--retry asks again)":
        "hub: {count} écartées : {translator} n'avait pas trouvé d'équivalent (--retry redemande)",
    "nothing to propose for {target}": "rien à proposer pour {target}",
    "{count} proposed, {rejected} without a usable proposal":
        "{count} proposées, {rejected} sans proposition utilisable",
    "none is verified: run each one, then `hub verify <id> --shell {target}`":
        "aucune n'est vérifiée : lance chacune, puis `hub verify <id> --shell {target}`",
    "give one recipe id, or --all": "donne l'id d'une recette, ou --all",
    "--all only fills in missing spellings: --replace takes one recipe id":
        "--all ne remplit que les écritures manquantes : --replace prend l'id d'une recette",
    "nothing recorded: this spelling will not be proposed again":
        "rien d'enregistré : cette écriture ne sera plus proposée",
    "failed": "échec",
    "answered": "réponse reçue",
    "no translator: set HUB_TRANSLATOR (for example `ollama run <model>` or `claude -p`), or pip install "
    "\"shell-hub[anthropic]\"":
        "aucun traducteur : règle HUB_TRANSLATOR (par exemple `ollama run <modèle>` ou `claude -p`), ou pip install "
        "\"shell-hub[anthropic]\"",
    "for the {target} spelling of {id}": "l'écriture pour {target} de {id}",
    "the model found no faithful equivalent in {target}": "le modèle n'a pas trouvé d'équivalent fidèle dans {target}",
    "the proposal uses parameters the recipe does not have: {names}":
        "la proposition utilise des paramètres que la recette n'a pas : {names}",
    "the proposal drops parameters: {names}": "la proposition perd des paramètres : {names}",
    "the model declined to answer": "le modèle a refusé de répondre",
    "the model's answer was cut off": "la réponse du modèle a été coupée",
    "the translator command is empty": "la commande du traducteur est vide",
    "translator not found on PATH: {program}": "traducteur introuvable dans le PATH : {program}",
    "the translator failed ({code}): {detail}": "le traducteur a échoué ({code}) : {detail}",
    "the question looks like it holds a secret: nothing was sent":
        "la demande semble contenir un secret : rien n'a été envoyé",
    ", up to {seconds} seconds": ", jusqu'à {seconds} secondes",
    "hub: asking {translator} {what}{wait}...": "hub: question à {translator} : {what}{wait}...",
    "the anthropic translator needs: pip install \"shell-hub[anthropic]\"":
        "le traducteur anthropic demande : pip install \"shell-hub[anthropic]\"",
    "no valid Claude API credentials: run `ant auth login` or set ANTHROPIC_API_KEY":
        "pas d'identifiants valides pour l'API Claude : lance `ant auth login` ou règle ANTHROPIC_API_KEY",
    "the Claude API is rate limited: try again later": "l'API Claude limite le nombre de demandes : réessaie plus tard",
    "the Claude API answered {status}: {message}": "l'API Claude a répondu {status} : {message}",
    "the Claude API could not be reached": "l'API Claude est injoignable",
    "the translator gave no answer in {seconds} seconds: {spec}":
        "le traducteur n'a pas répondu en {seconds} secondes : {spec}",
    "the translator could not be started: {exc}": "le traducteur n'a pas pu démarrer : {exc}",
    "no output": "aucune sortie",
    # update
    "neither pip nor uv is there to install {source}": "ni pip ni uv n'est là pour installer {source}",
    "Run `hub init` once to finish.": "Lance une fois `hub init` pour terminer.",
    "cannot look for a new version: no release, and no version on main":
        "impossible de chercher une nouvelle version : aucune version publiée, et aucune sur main",
    "hub {version} is installed, {latest} is available": "hub {version} est installé, {latest} est disponible",
    "this copy runs from a working folder: update it with git pull":
        "cette copie tourne depuis un dossier de travail : mets-la à jour avec git pull",
    "This copy is the Windows program. If scoop installed it: scoop update shell-hub\nOtherwise take the new one at "
    "https://github.com/{repo}/releases/latest":
        "Cette copie est le programme Windows. Si scoop l'a installée : scoop update shell-hub\nSinon, prends la "
        "nouvelle sur https://github.com/{repo}/releases/latest",
    "to install it: {command}": "pour l'installer : {command}",
    "The update goes on in a new window. If none opens, paste this line:\n{command}":
        "La mise à jour se poursuit dans une nouvelle fenêtre. Si aucune ne s'ouvre, colle cette ligne :\n{command}",
    "the update failed (exit code {code}); hub {version} was installed before it":
        "la mise à jour a échoué (code {code}) ; hub {version} était installé avant elle",
    "hub {version} is installed.": "hub {version} est installé.",
    "{source} is installed.": "{source} est installé.",
    "cannot look for a new version: {url} answered {code}":
        "impossible de chercher une nouvelle version : {url} a répondu {code}",
    "cannot look for a new version: {exc}": "impossible de chercher une nouvelle version : {exc}",
    "the last release has an unexpected name: {tag!r}": "la dernière version publiée a un nom inattendu : {tag!r}",
    "cannot open a window for the update ({exc}); paste this line:\n{command}":
        "impossible d'ouvrir une fenêtre pour la mise à jour ({exc}) ; colle cette ligne :\n{command}",
    "hub {version} is up to date": "hub {version} est à jour",
    "{command} did not start: {exc}": "{command} n'a pas démarré : {exc}",
    "Waiting for hub to end...": "Attente de la fin de hub...",
    "The update failed: the lines above say why.": "Mise a jour impossible : les lignes ci-dessus disent pourquoi.",
    "Done. Run hub init once to finish.": "Fini. Lance une fois hub init pour terminer.",
    # verify
    "{id}: no longer verified in {mark}": "{id} : n'est plus vérifiée dans {mark}",
    "{id}: verified in {mark}": "{id} : vérifiée dans {mark}",
    # danger
    "deletes": "supprime",
    "overwrites": "écrase",
    "kills": "arrête un processus ou la machine",
    " and ": " et ",
    # picker
    "not a POSIX terminal": "pas un terminal POSIX",
    "not a Windows console": "pas une console Windows",
    "Git Bash's terminal is not a Windows console": "le terminal de Git Bash n'est pas une console Windows",
    "HUB_NO_TTY is set": "HUB_NO_TTY est défini",
    "  nothing matches: erase a word, or Esc": "  rien ne correspond : efface un mot, ou Échap",
    "nowhere yet": "nulle part pour l'instant",
    "no console": "pas de console",
    "this console does not take escape sequences": "cette console n'accepte pas les séquences d'échappement",
    "{shown} of {total}": "{shown} sur {total}",
    "  checked in: {shells}": "  vérifiée dans : {shells}",
    "deletes or overwrites": "supprime ou écrase",
    # proposal
    "the proposal looks like it holds a secret": "la proposition semble contenir un secret",
    "the proposal holds characters a terminal does not show":
        "la proposition contient des caractères qu'un terminal n'affiche pas",
    "this proposal was already refused (--retry forgets the refusals)":
        "cette proposition a déjà été refusée (--retry oublie les refus)",
    "syntax read by {shells}, not run": "syntaxe lue par {shells}, sans lancer la commande",
    "syntax not checked: no reader for {shell} here": "syntaxe non contrôlée : rien ici ne sait lire {shell}",
    "careful: this command {effects}": "attention : cette commande {effects}",
    # fav, script
    "FAVOURITES": "FAVORIS",
    "({count} steps)": "({count} étapes)",
    "pin recipes and scripts at the top of the picker; alone, list your favourites":
        "épingle des recettes et des scripts en tête du choix ; seule, liste tes favoris",
    "no longer a favourite": "retire des favoris",
    "no favourite yet: hub fav <id> pins a recipe at the top of the picker":
        "pas encore de favori : hub fav <id> épingle une recette en tête du choix",
    "{id}: no longer a favourite": "{id} : retirée des favoris",
    "★ {id}: at the top of the picker": "★ {id} : en tête du choix",
    "save commands you ran as one script, with parameters, found again in the picker":
        "enregistre des commandes déjà lancées comme un script, avec des paramètres, retrouvé dans le choix",
    "only the commands that hold these words": "seulement les commandes qui contiennent ces mots",
    "take what ran without error in this session of hub sessions":
        "prend ce qui a tourné sans erreur dans cette session de hub sessions",
    "the shell the commands were typed in": "le shell où les commandes ont été tapées",
    "the history file to read": "le fichier d'historique à lire",
    "list the scripts and their steps": "liste les scripts et leurs étapes",
    "no history file found for {shell}: pass --history-file, or --session":
        "aucun fichier d'historique trouvé pour {shell} : passe --history-file, ou --session",
    "hub> the steps, in order, such as 3 5-7 (empty to cancel): ":
        "hub> les étapes, dans l'ordre, par exemple 3 5-7 (vide pour annuler) : ",
    "  numbers from 1 to {last}, with - for a range": "  des numéros de 1 à {last}, avec - pour une suite",
    "no script yet: hub script makes one of commands you ran":
        "pas encore de script : hub script en fait un avec des commandes déjà lancées",
    "no command to make a script of": "aucune commande dont faire un script",
    # store
    "{who}: a step must be a command, between quotes when it holds `: `: {step}":
        "{who} : une étape doit être une commande, entre guillemets si elle contient `: ` : {step}",
    "{where}: a script needs a shell: any cannot say how to stop at a step that fails":
        "{where} : un script a besoin d'un shell : any ne peut pas dire comment s'arrêter à une étape qui échoue",
    "parameter {name}: unknown key {key}": "paramètre {name} : clé inconnue {key}",
    "{source}: a recipe must be a mapping": "{source} : une recette doit être un ensemble de clés et de valeurs",
    "{who}: unknown keys {keys}": "{who} : clés inconnues {keys}",
    "{who}: params must be a mapping": "{who} : params doit être un ensemble de clés et de valeurs",
    "{who}: variants must be a mapping": "{who} : variants doit être un ensemble de clés et de valeurs",
    "{source}: the file must hold a list of recipes": "{source} : le fichier doit contenir une liste de recettes",
    "parameter {name}: choices and choices_from exclude each other":
        "paramètre {name} : choices et choices_from s'excluent",
    "{name}: not a file of the store": "{name} : pas un fichier du magasin",
    "{id}: no spelling for {shell}": "{id} : pas d'écriture pour {shell}",
    "{source}: format must be a whole number": "{source} : format doit être un nombre entier",
    "{source}: written by a newer hub (format {written}, this one reads up to {format}): update hub":
        "{source} : écrit par un hub plus récent (format {written}, celui-ci lit jusqu'à {format}) : mets hub à jour",
    "{source}: unknown keys {keys}": "{source} : clés inconnues {keys}",
    "{path}: not a UTF-8 file: save it again as UTF-8":
        "{path} : ce fichier n'est pas en UTF-8 : enregistre-le à nouveau en UTF-8",
    "parameter {name}: choices must be a list of values": "paramètre {name} : choices doit être une liste de valeurs",
    "parameter {name}: choices_from must be a command on one line":
        "paramètre {name} : choices_from doit être une commande sur une seule ligne",
    "{where}: id must be lowercase letters, digits and dashes":
        "{where} : l'id ne prend que des minuscules sans accent, des chiffres et des tirets",
    "{where}: intent is empty": "{where} : l'intention est vide",
    "{where}: no variant": "{where} : aucune écriture",
    "{where}: parameter {name} is used but not declared": "{where} : le paramètre {name} est utilisé mais pas déclaré",
    "{where}: parameter {name} is declared but not used": "{where} : le paramètre {name} est déclaré mais pas utilisé",
    "cmd would replace %{name}% in this address: use another shell":
        "cmd remplacerait %{name}% dans cette adresse : utilise un autre shell",
    "{id}: parameter {name} has no value": "{id} : le paramètre {name} n'a pas de valeur",
    "{id}: parameter {name} takes one of: {values}": "{id} : le paramètre {name} prend une de ces valeurs : {values}",
    "parameter {name}: write each choice as text, between quotes for words such as yes or no":
        "paramètre {name} : écris chaque choix comme du texte, entre guillemets pour des mots comme yes ou no",
    "parameter {name}: choices_from looks like it holds a secret":
        "paramètre {name} : choices_from semble contenir un secret",
    "{where}: id already used in {file}": "{where} : id déjà utilisé dans {file}",
    "{where}: alias {alias} must be lowercase letters, digits and dashes":
        "{where} : l'alias {alias} ne prend que des minuscules sans accent, des chiffres et des tirets",
    "{where}: needs names {key}, which has no variant": "{where} : needs nomme {key}, qui n'a pas d'écriture",
    "{where}: unknown shell {shell}": "{where} : shell inconnu {shell}",
    "{where}: unknown system in {shell}: use {systems}": "{where} : système inconnu dans {shell} : utilise {systems}",
    "{where}: empty {shell} variant": "{where} : écriture {shell} vide",
    "{where}: the {shell} variant holds a control character":
        "{where} : l'écriture {shell} contient un caractère de contrôle",
    "{where}: the {shell} variant looks like it holds a secret":
        "{where} : l'écriture {shell} semble contenir un secret",
    "{where}: verified names an unknown shell {shell}": "{where} : verified nomme un shell inconnu {shell}",
    "parameter {name}: the default is not one of the choices":
        "paramètre {name} : la valeur par défaut n'est pas dans choices",
    "{where}: alias {alias} is the id of a recipe": "{where} : l'alias {alias} est l'id d'une recette",
    "{where}: needs takes the name of a program, not {tool!r}":
        "{where} : needs prend le nom d'un programme, pas {tool!r}",
    "hub: left out, {exc}": "hub: écarté, {exc}",
    "{where}: alias {alias} already used by {other}": "{where} : l'alias {alias} est déjà utilisé par {other}",
    # output
    "cut short": "interrompue",
    "running": "en cours",
    "no code": "sans code",
    "code {code}": "code {code}",
    "(left out: it may hold a secret)": "(écartée : elle contient peut-être un secret)",
    "[left out: it may hold a secret]": "[écarté : contient peut-être un secret]",
    "       in {folder}": "       dans {folder}",
    "[… {count} lines not kept: the output was too long]":
        "[… {count} lignes non gardées : la sortie était trop longue]",
    "(it wrote nothing)": "(elle n'a rien écrit)",
    "--forget takes the number of a command, or all": "--forget prend le numéro d'une commande, ou all pour tout",
    "{count} commands erased, with their output": "{count} commandes effacées, avec leur sortie",
    "nothing kept yet: only what runs in a session of hub sessions is":
        "rien de gardé pour l'instant : seul l'est ce qui tourne dans une session de hub sessions",
    "no command {number} is kept": "aucune commande {number} n'est gardée",
    "no command is kept": "aucune commande n'est gardée",
    "              and {count} more lines": "              et {count} autres lignes",
    "nothing matches « {query} »": "rien ne correspond à « {query} »",
    "no command to show": "aucune commande à montrer",
    "The whole output of one: hub output --show NUMBER": "Toute la sortie d'une commande : hub output --show NUMÉRO",
    "HUB_OUTPUT_DAYS is {text}: it takes a number of days, 0 to keep nothing":
        "HUB_OUTPUT_DAYS vaut {text} : il faut un nombre de jours, 0 pour ne rien garder",
    "find a command of your sessions by what it wrote, with its exit code":
        "retrouve une commande de tes sessions par ce qu'elle a écrit, avec son code de retour",
    "words of the command or of its output; without any, the latest commands":
        "des mots de la commande ou de sa sortie ; sans rien, les dernières commandes",
    "print the whole output of this command": "affiche toute la sortie de cette commande",
    "print the whole output of the last command that ended": "affiche toute la sortie de la dernière commande terminée",
    "only the commands that failed": "seulement les commandes qui ont échoué",
    "only this session": "seulement cette session",
    "only the last DAYS": "seulement les derniers DAYS jours",
    "erase this command and its output; all erases everything": "efface cette commande et sa sortie ; all efface tout",
    "the latest commands of your sessions, with their exit code":
        "les dernières commandes de tes sessions, avec leur code de retour",
    "where was that error, in a command or in what it wrote":
        "où était cette erreur, dans une commande ou dans ce qu'elle a écrit",
    "what failed in the last day": "ce qui a échoué depuis un jour",
    "everything command 42 wrote": "tout ce que la commande 42 a écrit",
    # syntax
    "syntax error": "erreur de syntaxe",
    "{name} cannot read it: {error}": "{name} ne sait pas la lire : {error}",
    # keys
    "hub: pick a recipe in a new tab": "hub : choisir une recette dans un nouvel onglet",
    "Nothing was written. In VS Code, press Ctrl+Shift+P, choose « Preferences: Open Keyboard Shortcuts "
    "(JSON) »\nand paste this; if the file already holds shortcuts, add only the two entries beside them.":
        "Rien n'a été écrit. Dans VS Code, appuie sur Ctrl+Maj+P, choisis « Preferences: Open Keyboard Shortcuts "
        "(JSON) »\npuis colles-y ceci ; si le fichier contient déjà des raccourcis, ajoute seulement les deux entrées "
        "à côté d'eux.",
    "Nothing was written. In Windows Terminal, press Ctrl+Shift+, to open settings.json\n"
    "and add this entry to the \"actions\" list. Ctrl+Shift+G then opens the picker in a new tab.":
        "Rien n'a été écrit. Dans Windows Terminal, clique sur la flèche des onglets, puis sur Paramètres et sur\n"
        "« Ouvrir le fichier JSON », et ajoute cette entrée à la liste « actions ». Ctrl+Maj+G ouvre alors le choix\n"
        "dans un nouvel onglet.",
    # wave
    "Pick a recipe in a new terminal": "Choisir une recette dans un nouveau terminal",
    "Nothing was written. In a Wave terminal, open the file with: wsh editconfig widgets.json\n"
    "then paste this in it; if it already holds widgets, add only the \"hub\" entry beside them.":
        "Rien n'a été écrit. Dans un terminal de Wave, ouvre le fichier avec : wsh editconfig widgets.json\n"
        "puis colles-y ceci ; s'il contient déjà des widgets, ajoute seulement l'entrée « hub » à côté d'eux.",
    # mcp
    "let an agent work in sessions you watch (MCP server, Windows)":
        "laisse un agent travailler dans des sessions que tu regardes (serveur MCP, Windows)",
    "hub mcp is for the sessions of Windows; on Linux and macOS, an agent can use tmux":
        "hub mcp sert les sessions de Windows ; sous Linux et macOS, un agent peut utiliser tmux",
    "an agent starts this, not you; for Claude Code: {command}":
        "c'est un agent qui lance cette commande, pas toi ; pour Claude Code : {command}",
    "started by the agent; for Claude Code: claude mcp add --scope user hub -- hub mcp":
        "lancé par l'agent ; pour Claude Code : claude mcp add --scope user hub -- hub mcp",
    # sessions
    "shells that go on when their window is closed (Windows)":
        "des shells qui continuent quand leur fenêtre est fermée (Windows)",
    "the sessions, and what each is doing (the default)": "les sessions et l'état de chacune (par défaut)",
    "open a session, or find it again; F12 leaves it without ending it":
        "ouvre une session, ou la retrouve ; F12 la quitte sans l'arrêter",
    "default: the name of the current folder": "par défaut : le nom du dossier courant",
    "default: the shell you are in": "par défaut : le shell où tu es",
    "another program to run, after the name and --": "un autre programme à lancer, après le nom et --",
    "close the window of a session, which goes on": "ferme la fenêtre d'une session, qui continue",
    "default: the session you are in": "par défaut : la session où tu es",
    "give a session another name": "donne un autre nom à une session",
    "the item of the Brain it is for; default: the one the git branch names":
        "l'item du Brain auquel elle sert ; par défaut : celui que nomme la branche git",
    "the item of the Brain a session is for, and what waits for you on it":
        "l'item du Brain auquel sert une session, et ce qui t'attend dessus",
    "choose the item: its id, or brain:PROJECT:ID": "choisit l'item : son identifiant, ou brain:PROJET:ID",
    "forget the choice: the git branch says it again": "oublie ce choix : la branche git le dit de nouveau",
    "({count} waiting for you)": "({count} en attente de toi)",
    "{name} was opened by an older hub: close it and open it again to give it an item":
        "{name} a été ouverte par un hub plus ancien : ferme-la et rouvre-la pour lui donner un item",
    "chosen for this session": "choisi pour cette session",
    "named by the git branch": "nommé par la branche git",
    "not found in the Brain": "introuvable dans le Brain",
    "nothing waits for you on it": "rien ne t'attend dessus",
    "waiting for you:": "ce qui t'attend :",
    "to decide": "à décider",
    "to do": "à faire",
    "to allow": "à autoriser",
    "recommended: {option}": "recommandé : {option}",
    "you are in no session: give its name": "tu n'es dans aucune session : donne son nom",
    "no item: neither chosen nor named by the git branch; to choose one: hub sessions lot {name} --set ITEM":
        "aucun item : ni choisi, ni nommé par la branche git ; pour en choisir un : hub sessions lot {name} --set ITEM",
    "--lot needs a session that the hub holds: on Windows only":
        "--lot demande une session tenue par le hub : sous Windows seulement",
    "{said!r} is not an item of the Brain: give its id, such as wi-paint-door":
        "{said!r} n'est pas un item du Brain : donne son identifiant, comme wi-paint-door",
    "the Brain is not read while HUB_BRAIN is off": "le Brain n'est pas lu tant que HUB_BRAIN vaut off",
    "no item {item} in the Brain's projects on this computer":
        "aucun item {item} dans les projets du Brain sur cet ordinateur",
    "end sessions, with the programs that run in them": "arrête des sessions, avec les programmes qui y tournent",
    "a session named after this folder, in the shell you are in":
        "une session au nom de ce dossier, dans le shell où tu es",
    "Git Bash, under a name you choose": "Git Bash, sous un nom choisi",
    "a program instead of a shell": "un programme au lieu d'un shell",
    "what runs, and what a restart stopped": "ce qui tourne, et ce qu'un redémarrage a arrêté",
    "end it for good": "l'arrête pour de bon",
    "{count} min": "{count} min",
    "{count} h": "{count} h",
    "{count} days": "{count} jours",
    "open": "ouverte",
    "waiting": "en attente",
    "stopped": "arrêtée",
    "hub sessions is for Windows; on Linux and macOS, tmux does this":
        "hub sessions est pour Windows ; sous Linux et macOS, tmux fait cela",
    "hub sessions is for Windows; on Linux and macOS, tmux does this. For a server: hub sessions open --ssh HOST":
        "hub sessions est pour Windows ; sous Linux et macOS, tmux fait cela. Pour un serveur : hub sessions open --ssh HOST",
    "on a server, in its tmux or Zellij": "sur un serveur, dans son tmux ou son Zellij",
    "on this server, in its tmux or Zellij; from any system":
        "sur ce serveur, dans son tmux ou son Zellij ; depuis n'importe quel système",
    "those of tmux and Zellij on this server, from any system":
        "celles de tmux et de Zellij sur ce serveur, depuis n'importe quel système",
    "{host!r} is not a server for ssh": "{host!r} n'est pas un serveur pour ssh",
    "neither tmux nor Zellij on this server: what runs here stops if the connection is cut":
        "ni tmux ni Zellij sur ce serveur : ce qui tourne ici s'arrête si la connexion est coupée",
    "no answer from {host} (ssh ended with code {code})":
        "pas de réponse de {host} (ssh s'est terminé avec le code {code})",
    "{host} has neither tmux nor Zellij: nothing goes on there without a window":
        "{host} n'a ni tmux ni Zellij : rien n'y continue sans fenêtre",
    "no session on {host}; to open one: hub sessions open NAME --ssh {host}":
        "aucune session sur {host} ; pour en ouvrir une : hub sessions open NOM --ssh {host}",
    "--ssh opens the shell of the server: give neither a shell nor a program":
        "--ssh ouvre le shell du serveur : ne donne ni shell ni programme",
    "The connection to {host} failed or was cut. To connect again: hub sessions open {name}":
        "La connexion à {host} a échoué ou a été coupée. Pour la reprendre : hub sessions open {name}",
    "closed here; in tmux or Zellij it goes on: hub sessions list --ssh {host}":
        "fermée ici ; dans tmux ou Zellij, elle continue : hub sessions list --ssh {host}",
    "no session {name}: see hub sessions": "pas de session {name} : voir hub sessions",
    "no session; to open one here: hub sessions open": "aucune session ; pour en ouvrir une ici : hub sessions open",
    "a session is already called {name}": "une session s'appelle déjà {name}",
    "{shell} was not found on this computer": "{shell} est introuvable sur cet ordinateur",
    "a session cannot open in the window of Git Bash: use Git Bash in Windows Terminal":
        "une session ne peut pas s'ouvrir dans la fenêtre de Git Bash : utilise Git Bash dans Windows Terminal",
    "you are in the session {name}: leave it first, with F12":
        "tu es dans la session {name} : quitte-la d'abord, avec F12",
    "{name} already runs: open it without a shell, or choose another name":
        "{name} tourne déjà : ouvre-la sans préciser de shell, ou choisis un autre nom",
    "you are in no session: give the name of the one to detach":
        "tu n'es dans aucune session : donne le nom de celle à détacher",
    "this session was opened as administrator: reach it from an administrator window":
        "session ouverte en administrateur : rejoins-la depuis une fenêtre administrateur",
    "this session does not answer (process {pid})": "cette session ne répond pas (processus {pid})",
    "something else answers in place of this session": "autre chose répond à la place de cette session",
    "{name!r} cannot name a session: use letters, digits, - and _":
        "{name!r} ne peut pas nommer une session : utilise des lettres, des chiffres, - et _",
    "{file} is damaged: delete it to forget this session": "{file} est abîmé : supprime-le pour oublier cette session",
    "see {file}": "voir {file}",
    "the session did not start: {reason}": "la session n'a pas démarré : {reason}",
    "open a session from a terminal window": "ouvre une session depuis une fenêtre de terminal",
    "[{name} goes on. To find it again: hub sessions open {name}]":
        "[{name} continue. Pour la retrouver : hub sessions open {name}]",
    "[{name} ended, exit code {code}]": "[{name} est terminée, code de sortie {code}]",
    "[{name} was opened in another window]": "[{name} a été ouverte dans une autre fenêtre]",
    "[{name} was lost: its process is gone. To start it again in its folder: hub sessions open {name}]":
        "[{name} est perdue : son processus a disparu. Pour la relancer dans son dossier : hub sessions open {name}]",

    # agents
    "the Claude Code agents of this computer: who works, who waits for you":
        "les agents Claude Code de cet ordinateur : lequel travaille, lequel t'attend",
    "also those that have ended and are more than a day old": "aussi ceux qui sont terminés et ont plus d'un jour",
    "keep the list up to date, and notify when an agent waits":
        "tient la liste à jour, et prévient quand un agent attend",
    "for another program": "pour un autre programme",
    "those that wait for you come first": "ceux qui t'attendent viennent en premier",
    "in a corner of the screen, with a notification when one waits":
        "dans un coin de l'écran, avec une notification quand l'un attend",
    "for a dashboard or a script": "pour un tableau de bord ou un script",
    "waits for you": "t'attend",
    "working": "travaille",
    "finished": "a fini",
    "in error": "en erreur",
    "was stopped": "arrêté",
    "idle": "au repos",
    "a permission": "une autorisation",
    "an answer": "une réponse",
    "a permission of the sandbox": "une autorisation du bac à sable",
    "a request of a worker": "une demande d'un sous-agent",
    "an open dialog": "une fenêtre de choix ouverte",
    "no agent is running": "aucun agent ne tourne",
    "{count} older ones have ended: hub agents --all": "{count} plus anciens sont terminés : hub agents --all",
    "Ctrl+C to leave": "Ctrl+C pour quitter",
    "{name} waits for you": "{name} t'attend",
    "Claude Code was not found: its claude command must be on the PATH":
        "Claude Code est introuvable : sa commande claude doit être dans le PATH",
    "claude agents --json does not answer": "claude agents --json ne répond pas",
    "claude agents --json failed; an old Claude Code does not have it (claude update): {reason}":
        "claude agents --json a échoué ; un ancien Claude Code ne l'a pas (claude update) : {reason}",
    "the answer of claude agents --json was not understood: {reason}":
        "la réponse de claude agents --json n'a pas été comprise : {reason}",
    # agent-log, output --agents
    "{file} was not understood: nothing was changed": "{file} n'a pas été compris : rien n'a été changé",
    "what Claude Code said of its command was not understood: {reason}":
        "ce que Claude Code a dit de sa commande n'a pas été compris : {reason}",
    "on: the commands of Claude Code are kept; to read them: hub output --agents":
        "actif : les commandes de Claude Code sont gardées ; pour les lire : hub output --agents",
    "off: to keep the commands Claude Code runs: hub agent-log on":
        "inactif : pour garder les commandes que lance Claude Code : hub agent-log on",
    "hook added to {file}": "hook ajouté à {file}",
    "it was already on": "il était déjà actif",
    "To read what the agents ran: hub output --agents": "Pour lire ce que les agents ont lancé : hub output --agents",
    "hook taken out of {file}": "hook retiré de {file}",
    "it was already off": "il était déjà inactif",
    "keep the commands Claude Code runs by itself, for hub output --agents (Windows)":
        "garde les commandes que Claude Code lance lui-même, pour hub output --agents (Windows)",
    "is it on? (the default)": "est-il actif ? (par défaut)",
    "add the hook to the settings of Claude Code": "ajoute le hook aux réglages de Claude Code",
    "take the hook out; what was kept stays": "retire le hook ; ce qui a été gardé reste",
    "what the hook runs: reads one command of Claude Code on its input":
        "ce que lance le hook : lit une commande de Claude Code sur son entrée",
    "nothing kept yet: to keep what Claude Code runs, hub agent-log on":
        "rien de gardé pour l'instant : pour garder ce que lance Claude Code, hub agent-log on",
    "but an agent ran some: add --agents": "mais un agent en a lancé : ajoute --agents",
    "what agents ran, in place of what you ran": "ce que les agents ont lancé, à la place de ce que tu as lancé",
    # brain, lot
    "lot {lot}": "lot {lot}",
    "(+{count} in progress)": "(+{count} en cours)",
    "no lot in progress: no Brain found from this folder, or nothing open in it":
        "aucun lot en cours : pas de Brain trouvé depuis ce dossier, ou rien d'ouvert dedans",
    "project": "projet",
    "wave": "vague",
    "this branch": "cette branche",
    "in progress": "en cours",
    "show the lot in progress in the Brain; reads its files, writes nothing":
        "montre le lot en cours dans le Brain ; lit ses fichiers, n'écrit rien",
    # shift, focus
    "time not known": "durée non connue",
    "hub: stopped at {step}. Nothing more is given.": "hub : arrêté à {step}. Plus rien n'est donné.",
    "     hub shift retry takes it again there, hub shift quit ends it":
        "     hub shift retry le reprend là, hub shift quit y met fin",
    "started: Ctrl+G gives the first command. The hub runs nothing: you press Enter":
        "commencé : Ctrl+G donne la première commande. Le hub ne lance rien : c'est toi qui appuies sur Entrée",
    "taken again at {step}: Ctrl+G gives its command": "repris à {step} : Ctrl+G donne sa commande",
    "ended before its last step. What was done stays noted in {folder}":
        "terminé avant sa dernière étape. Ce qui a été fait reste noté dans {folder}",
    "heavy: no way back, or it cuts an access": "lourd : sans retour possible, ou il coupe un accès",
    "needs": "il faut",
    "before it": "avant lui",
    "to confirm": "à confirmer",
    "never at": "jamais à",
    "     in the sheet, not a step: {title}": "     dans la fiche, hors des étapes : {title}",
    "hub: no shift is open: hub shift start <sheet>": "hub : aucun quart en cours : hub shift start <fiche>",
    "no shift is open: hub shift start <sheet>": "aucun quart en cours : hub shift start <fiche>",
    "a shift is already open: hub shift shows it, hub shift quit ends it":
        "un quart est déjà en cours : hub shift le montre, hub shift quit y met fin",
    "the sheet forbids {hours}: not started": "la fiche interdit {hours} : pas commencé",
    "Start this shift?": "Commencer ce quart ?",
    "hub: the sheet asks to wait {count} min more before {step}":
        "hub : la fiche demande d'attendre encore {count} min avant {step}",
    "hub: the sheet forbids {hours}: nothing is given now":
        "hub : la fiche interdit {hours} : rien n'est donné maintenant",
    "     no command: do what the sheet says, {file}": "     pas de commande : fais ce que dit la fiche, {file}",
    "hub: this command is written for {wanted}, and this is {shell}: open the right shell":
        "hub : cette commande est écrite pour {wanted}, et ici c'est {shell} : ouvre le bon shell",
    "hub: this command {effects}: read it before you press Enter":
        "hub : cette commande {effects} : lis-la avant d'appuyer sur Entrée",
    "stopped at {step}": "arrêté à {step}",
    "the proof of {step} is awaited: Ctrl+G asks for it": "la preuve de {step} est attendue : Ctrl+G la demande",
    "Ctrl+G gives the next command": "Ctrl+G donne la commande suivante",
    "[y/n, empty to cancel]": "[o/n, vide pour annuler]",
    "expected: {proof}": "attendu : {proof}",
    "Is the proof there?": "La preuve est-elle là ?",
    "Did it work?": "Est-ce que ça a marché ?",
    "hub: the shift is over, every proof was there: {title}":
        "hub : le quart est fini, chaque preuve était là : {title}",
    "     you may stop here": "     tu peux t'arrêter ici",
    "     the next step must start within {hours} h": "     l'étape suivante doit commencer dans les {hours} h",
    "Is it there: {name}?": "Présent : {name} ?",
    "Did it end, its delay over: {name}?": "Terminé, et son délai passé : {name} ?",
    "Does it hold: {name}?": "Est-ce vrai : {name} ?",
    "hub: not started": "hub : pas commencé",
    "{count} code fences with no language are not read as commands":
        "{count} blocs de code sans langage ne sont pas lus comme des commandes",
    "no command: a gesture": "pas de commande : un geste",
    "What did you see? (empty: nothing to note) ": "Qu'as-tu vu ? (vide : rien à noter) ",
    "a file of the shift has no relative path: {name}": "un fichier du quart n'a pas un chemin relatif : {name}",
    "{file} changed since the shift was frozen: its SHA-256 is another":
        "{file} a changé depuis le gel du quart : son SHA-256 est un autre",
    "{file}: a code fence is never closed": "{file} : un bloc de code n'est jamais fermé",
    "{file} is not a shift this hub reads (v: 1 of the Brain's format)":
        "{file} n'est pas un quart que ce hub sait lire (v: 1 du format du Brain)",
    "{file}: a shift needs its steps, each with an id": "{file} : il faut au quart ses étapes, chacune avec un id",
    "{file}: the block « {title} » of the sheet is no step of the shift":
        "{file} : le bloc « {title} » de la fiche n'est pas une étape du quart",
    "{file} was written by another version of the hub": "{file} a été écrit par une autre version du hub",
    "the sheet of « {title} » changed since you started it: read it again, then hub shift quit and hub shift start":
        "la fiche de « {title} » a changé depuis le début : relis-la, puis hub shift quit et hub shift start",
    "{file}: no such file": "{file} : ce fichier n'existe pas",
    "{file}: too large for a sheet": "{file} : trop gros pour une fiche",
    "{file}: not UTF-8 text": "{file} : ce n'est pas du texte UTF-8",
    "{file}: {step} holds a character that does not show: the hub does not put it on a line":
        "{file} : {step} contient un caractère qui ne se voit pas : le hub ne le met pas sur une ligne",
    "{file} is not a shift: a sheet starts with its data between two lines ---":
        "{file} n'est pas un quart : une fiche commence par ses données entre deux lignes ---",
    "{file}: step {step} must have one heading of its own in the sheet: `brain shift check` says more":
        "{file} : l'étape {step} doit avoir un titre à elle, et un seul, dans la fiche : `brain shift check` en dit plus",
    "forbidden hours that cannot be read: {hours}": "heures interdites illisibles : {hours}",
    "nothing was given yet for {step}: Ctrl+G, or hub shift next, gives its command":
        "rien n'a encore été donné pour {step} : Ctrl+G, ou hub shift next, donne sa commande",
    "a condition of the shift names neither a probe nor what a person confirms":
        "une condition du quart ne nomme ni une sonde ni ce qu'une personne confirme",
    "the shift is stopped: hub shift retry takes it again at {step}":
        "le quart est arrêté : hub shift retry le reprend à {step}",
    "the shift is not stopped": "le quart n'est pas arrêté",
    "play a planned series of commands from its sheet, one at a time, up to the first that fails (the format of `brain shift check`)":
        "déroule un quart depuis sa fiche, une commande à la fois, jusqu'à la première qui échoue (le format de `brain shift check`)",
    "read a sheet: its steps, commands and proofs; starts nothing":
        "lit une fiche : ses étapes, ses commandes et ses preuves ; ne commence rien",
    "confirm what must hold, then open the shift": "confirme ce qui doit être vrai, puis ouvre le quart",
    "the sheet (.md), or the data file beside a frozen one (.yaml)":
        "la fiche (.md), ou le fichier de données à côté d'une fiche gelée (.yaml)",
    "ask for the proof, then print the next command (Ctrl+G does the same)":
        "demande la preuve, puis imprime la commande suivante (Ctrl+G fait de même)",
    "take a stopped shift again, at the command that failed": "reprend un quart arrêté, à la commande qui a échoué",
    "end the shift before its last step": "termine le quart avant sa dernière étape",
    "what a sheet holds, before you play it": "ce que contient une fiche, avant de la jouer",
    "then Ctrl+G gives each command": "puis Ctrl+G donne chaque commande",
    "where you are": "où tu en es",
    "SHIFT": "QUART",
    "The shift cannot go on": "Le quart ne peut pas continuer",
    "Stopped at {step}": "Arrêté à {step}",
    "hub shift retry takes it again": "hub shift retry le reprend",
    "Is the proof of {step} there?": "La preuve de {step} est-elle là ?",
    "paused, {count} min left": "en pause, reste {count} min",
    # The commands that wait: groups.py, proposals.py, brain_queue.py, waiting.py, hub waiting, hub propose
    "shows this command, then asks before running it: {command}":
        "montre cette commande, puis demande avant de la lancer : {command}",
    "the option, its number, or how its name starts":
        "l'option, son numéro, ou le début de son nom",
    "this version of the Brain writes its queue in another way: hub update":
        "cette version du Brain écrit sa file autrement : hub update",
    "the brain command is not on the PATH":
        "la commande brain n'est pas dans le PATH",
    "a decision":
        "une décision",
    "an action":
        "une action",
    "do it first; this only says that it is done. {what}":
        "à faire d'abord ; la commande dit seulement que c'est fait. {what}",
    "the queue of the Brain was not understood: {reason}":
        "la file du Brain n'a pas été comprise : {reason}",
    "proposed ({id}): it waits in Ctrl+G and was not run; what becomes of it: hub waiting --all":
        "proposée ({id}) : elle attend dans Ctrl+G et n'a pas été lancée ; pour savoir ce qu'elle devient : hub waiting --all",
    "put on your line":
        "posée sur ta ligne",
    "refused":
        "refusée",
    "{count} entries in the Brain's queue":
        "{count} entrées dans la file du Brain",
    "refused: {command}":
        "refusée : {command}",
    "waiting again: {command}":
        "de nouveau en attente : {command}",
    "Proposed by agents:":
        "Proposées par des agents :",
    "Queue of the Brain, read {ago} ago:":
        "File du Brain, lue il y a {ago} :",
    "  … {count} more: hub waiting --all":
        "  … {count} de plus : hub waiting --all",
    "  {count} more hold no command to run: brain queue --all":
        "  {count} de plus n'ont pas de commande à lancer : brain queue --all",
    "The Brain's queue was not read: {problem}":
        "La file du Brain n'a pas été lue : {problem}",
    "Ctrl+G puts one on your line.":
        "Ctrl+G en pose une sur ta ligne.",
    "{ago} ago":
        "il y a {ago}",
    "The Brain's queue has not been read yet: hub waiting refresh":
        "La file du Brain n'a pas encore été lue : hub waiting refresh",
    "Nothing waits for you.":
        "Rien ne t'attend.",
    "the folder of this command is gone: {folder}":
        "le dossier de cette commande n'existe plus : {folder}",
    "; type « {word} » for all":
        " ; tape « {word} » pour tout voir",
    "the part « {name} » of Ctrl+G could not be read: {exc}":
        "la partie « {name} » de Ctrl+G n'a pas pu être lue : {exc}",
    "it waits in Ctrl+G; nothing is run":
        "elle attend dans Ctrl+G ; rien n'est lancé",
    "what waits, from the agents and the Brain":
        "ce qui attend, des agents et du Brain",
    "no to a proposed command":
        "non à une commande proposée",
    "RECIPES":
        "RECETTES",
    "Ctrl+X refuses it":
        "Ctrl+X la refuse",
    "there is no command":
        "il n'y a pas de commande",
    "the command is longer than {most} characters: put it in a script":
        "la commande dépasse {most} caractères : mets-la dans un script",
    "one line only: put several in a script, or propose them one by one":
        "une seule ligne : mets-en plusieurs dans un script, ou propose-les une par une",
    "say why: the person decides from it":
        "dis pourquoi : c'est ce qui permet de décider",
    "the reason looks like it holds a secret":
        "la raison semble contenir un secret",
    "no folder {folder}":
        "pas de dossier {folder}",
    "{count} commands wait already: the person has to look at them first":
        "{count} commandes attendent déjà : la personne doit d'abord les regarder",
    "no proposed command {id}":
        "pas de commande proposée {id}",
    "waits":
        "attend",
    "WAITING FOR YOU":
        "T'ATTENDENT",
    "written for {shell}: read it before running it here":
        "écrite pour {shell} : relis-la avant de la lancer ici",
    "queue read {ago} ago":
        "file lue il y a {ago}",
    "the commands that wait for you: proposed by agents, or in the Brain's queue":
        "les commandes qui t'attendent : proposées par des agents, ou dans la file du Brain",
    "also the proposals already taken or refused, and the whole queue":
        "aussi les propositions déjà prises ou refusées, et toute la file",
    "read the Brain's queue now":
        "lit la file du Brain maintenant",
    "take a proposed command away; the agent can read that you refused it":
        "retire une commande proposée ; l'agent peut lire que tu l'as refusée",
    "put back a proposed command you took or refused":
        "remet une commande proposée que tu as prise ou refusée",
    "leave a command in Ctrl+G for the person to run, with its reason (for agents)":
        "laisse dans Ctrl+G une commande à lancer par la personne, avec sa raison (pour les agents)",
    "one line, in the language of the person's shell":
        "une ligne, dans la langue du shell de la personne",
    "the reason, in a few words: the person decides from it":
        "la raison, en quelques mots : c'est ce qui permet de décider",
    "the shell it is written for (default: the person's)":
        "le shell pour lequel elle est écrite (par défaut : celui de la personne)",
    "where it must run (default: here)":
        "où elle doit tourner (par défaut : ici)",
    "who proposes it (default: the agent, when it says its name)":
        "qui la propose (par défaut : l'agent, quand il dit son nom)",
}
