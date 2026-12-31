# shell-hub

[English](README.en.md) · [Écrire une recette](docs/ecrire-une-recette.md) · [Dossiers et Wave Terminal](docs/dossiers-et-wave.md) · [Sessions durables](docs/sessions.md) · [Agents](docs/agents.md) · [Focus et quarts](docs/focus-et-quarts.md) · [Dépannage](docs/depannage.md)

Une mémoire de commandes favorites commune à tous les shells. Une recette est une intention
(« voir qui écoute sur un port ») avec son écriture pour chaque shell. Les recettes vivent en YAML
dans un dossier tenu dans git. `hub` les retrouve et pose la commande sur la ligne : il n'exécute
jamais rien lui-même.

C'est le premier pas du hub de shells : la mémoire de commandes seule, sans noyau de sessions.

## Installer

| Où | Commande |
| --- | --- |
| Partout, avec [pipx](https://pipx.pypa.io) et Python 3.10 ou plus récent | `pipx install git+https://github.com/RoJLD/shell-hub` |
| Partout, avec pip | `python -m pip install git+https://github.com/RoJLD/shell-hub` |
| Windows sans Python, avec [scoop](https://scoop.sh) | `scoop install https://github.com/RoJLD/shell-hub/releases/latest/download/shell-hub.json` |

Puis, une fois :

```
hub init
```

Pour mettre à jour, `hub update` installe la dernière version avec l'outil qui a servi à installer celle-ci (pip,
pipx ou uv) ; `hub update --check` dit seulement s'il y en a une. Sous Windows, la mise à jour se poursuit dans une
nouvelle fenêtre. Une copie installée par scoop se met à jour avec `scoop update shell-hub`.

`hub update` existe depuis la version 0.4.0. Depuis une version plus ancienne installée avec pip, une dernière fois :

```
python -m pip install --force-reinstall --no-deps git+https://github.com/RoJLD/shell-hub
```

`hub init` crée ton magasin, `~/.hub/recipes` (ou `$HUB_HOME/recipes`). Les 60 recettes de départ sont lues dans
le paquet installé et suivent donc ses mises à jour. En venant de la version 0.3 ou d'avant, lance `hub init` une
fois après la mise à jour : il retire les copies que l'ancienne version avait faites. Pour garder tes recettes dans
un dépôt git privé : `hub sync init --remote <adresse>`.

## Le raccourci Ctrl+G

| Shell | Ligne à ajouter | Fichier |
| --- | --- | --- |
| PowerShell 5.1 et 7 | `. "$HOME/.hub/shell/hub.ps1"` | `$PROFILE` |
| bash (Git Bash, WSL, Linux) | `. ~/.hub/shell/hub.bash` | `~/.bashrc` |
| zsh | `. ~/.hub/shell/hub.zsh` | `~/.zshrc` |
| fish | `source ~/.hub/shell/hub.fish` | `~/.config/fish/config.fish` |
| Nushell | `source ($nu.default-config-dir \| path join hub.nu)`, après avoir lancé une fois `hub shell-init nu \| save -f ($nu.default-config-dir \| path join hub.nu)` | `config.nu` |
| cmd avec [Clink](https://chrisant996.github.io/clink/) | `hub shell-init clink > "%LOCALAPPDATA%\clink\hub.lua"` | À lancer une fois |

`hub init` écrit ces scripts dans `~/.hub/shell` et montre la ligne exacte, aussi quand `$HUB_HOME` change ce dossier.
Le terminal les lit sans lancer le hub, et ils se mettent à jour au premier Ctrl+G qui suit une nouvelle version. Les
lignes d'avant, avec `hub shell-init`, marchent toujours, mais lancent le hub à chaque ouverture de terminal.

Ctrl+G ouvre le choix. Ce qui est déjà tapé sur la ligne sert de recherche. `hub` demande les
paramètres, puis remplace la ligne par la commande : c'est toi qui appuies sur Entrée.

La liste est celle de `fzf` s'il est installé, sinon un sélecteur intégré : elle se réduit pendant que tu tapes, les
flèches déplacent, Entrée choisit, Échap annule et Tab montre les détails. Ctrl+F épingle la recette choisie, ou la
retire : les favoris, marqués `★`, restent en tête, dans l'ordre où tu les as épinglés ; avec `fzf`, c'est `hub fav <id>`. `✓` marque une recette vérifiée dans ce
shell, `!` une commande qui supprime ou écrase. Dans Git Bash sans `fzf`, une liste numérotée la remplace. Si rien ne
se passe, vois le [dépannage](docs/depannage.md#ctrlg).

## Commandes

| Commande | Effet |
| --- | --- |
| `hub find port` | Cherche, sans tenir compte des accents ni de la casse |
| `hub show port-listen` | Montre une recette avec toutes ses écritures |
| `hub show port-listen --shell cmd -p port=3000` | Imprime la commande seule |
| `hub add <id> "<intention>" --bash "…" --pwsh "…" -p nom=défaut -t étiquette` | Ajoute une recette dans `local.yaml` |
| `hub add <id> "<intention>" --last` | Fait une recette de la dernière commande tapée |
| `hub add <id> "<intention>" --any "…" --project` | Garde la recette dans le dépôt git courant : voir [Les recettes d'un projet](#les-recettes-dun-projet) |
| `hub project` | Montre ce que le dépôt courant garde et ce que tu y choisis ; `trust` accepte ses recettes, `ignore` les écarte |
| `hub lot` | Montre le lot en cours dans le Brain, celui que le sélecteur affiche ; lit ses fichiers, n'écrit rien : voir [Le lot en cours](#le-lot-en-cours) |
| `hub shift` | Déroule un quart depuis sa fiche : une commande à la fois dans Ctrl+G, avec la preuve attendue, arrêt au premier échec. Voir [Focus et quarts](docs/focus-et-quarts.md) |
| `hub edit <id>` | Ouvre une recette dans ton éditeur ; une recette de départ devient la tienne |
| `hub mv <id> <nouvel id>` | Renomme une recette ; `--file` la change de fichier |
| `hub rm <id>` | Supprime une recette à toi, cache une recette de départ (`--undo` la remontre) |
| `hub export -o fichier.yaml` | Écrit tes recettes dans un fichier à transmettre |
| `hub import fichier.yaml` | Ajoute les recettes d'un fichier, sans remplacer les tiennes |
| `hub tldr tar git-commit` | Fait des recettes de [pages tldr](#les-recettes-de-tldr) : `--dry-run` les montre, `--remove` les retire |
| `hub sync` | Garde tes recettes dans un dépôt git privé, après avoir cherché les secrets |
| `hub verify <id>` | Note que la recette marche dans le shell courant |
| `hub check` | Valide les magasins de recettes |
| `hub doctor` | Dit ce que la machine et le shell offrent au hub, sans rien changer |
| `hub missing --shell cmd` | Liste les recettes sans écriture pour un shell |
| `hub translate <id> --to cmd` | Demande à un modèle l'écriture pour un autre shell, puis te demande de confirmer ; `--all` prend toutes les recettes qui n'en ont pas |
| `hub ask "<ce que tu veux faire>"` | Demande à un modèle une nouvelle recette, puis te demande de confirmer |
| `hub explain "<commande>"` | Demande à un modèle ce que fait une commande, ou une recette par son `id`, morceau par morceau |
| `hub history --shell pwsh` | Trie l'historique sans rien écrire : commandes fréquentes et encore utilisées, dossiers où l'on va, lignes écrites par les outils. `--sort count` ou `recent`, `--recent 2000` pour la fin du fichier, `--since 30` pour les derniers jours quand le shell écrit des dates (pas PowerShell) |
| `hub history --add docker` | Fait une recette d'une ligne de l'historique qui contient ce mot, après confirmation |
| `hub fav <id>` | Épingle une recette ou un script en tête du choix, comme Ctrl+F dans le sélecteur ; `--remove` la retire, `hub fav` seul liste tes favoris |
| `hub script` | Fait un script de commandes déjà lancées : voir [Les scripts](#les-scripts) |
| `hub history --zoxide` | Imprime les lignes `zoxide add` qui apprennent tes dossiers fréquents à zoxide, à coller toi-même |
| `hub mcp` | Sous Windows, laisse un agent [travailler dans une session que tu regardes](docs/agents.md#donner-une-session-à-un-agent) |
| `hub output refused` | Retrouve une commande de tes sessions par ce qu'elle a écrit, avec son code de retour ; voir [Retrouver une commande et sa sortie](docs/sorties.md) |
| `hub go [mots]` | Choisit un dossier avec yazi et zoxide, puis imprime le `cd` qui y mène ; [sur Ctrl+O](docs/dossiers-et-wave.md#aller-dans-un-dossier-avec-ctrlo), il l'écrit sur la ligne |
| `hub tree` | Montre les dossiers en arborescence, avec ce que git voit modifié ; [sur Ctrl+T](docs/dossiers-et-wave.md#larborescence-à-côté-du-terminal-avec-ctrlt), dans un volet à côté du terminal qui écrit le `cd` ou le chemin choisi sur la ligne |
| `hub sessions` | Sous Windows, des [shells qui continuent](docs/sessions.md) quand leur fenêtre est fermée, et qu'on retrouve dans leur dossier après un redémarrage, avec l'[item du Brain](docs/sessions.md#litem-du-brain-dune-session) auquel chacun sert ; depuis tout système, avec `--ssh`, des [sessions sur un serveur](docs/sessions.md#sur-un-serveur-par-ssh) |
| `hub agents` | Les agents Claude Code de l'ordinateur : lequel travaille, lequel t'attend ; `--watch` prévient. Voir [Suivre les agents](docs/agents.md) |
| `hub waiting` | Les commandes qui t'attendent, aussi en tête de Ctrl+G : proposées par tes agents (`hub propose`) ou dans la file du Brain. Voir [Les commandes qui t'attendent](docs/agents.md#les-commandes-qui-tattendent) |
| `hub agent-log on` | Garde aussi ce que Claude Code lance lui-même ; `hub output --agents` le montre. Voir [Savoir ce qu'un agent a lancé](docs/agents.md#savoir-ce-quun-agent-a-lancé) |
| `hub wave` | Imprime un [bouton pour Wave Terminal](docs/dossiers-et-wave.md#un-bouton-dans-wave-terminal) qui ouvre le choix dans un nouveau terminal |
| `hub keys vscode` | Imprime le raccourci qui rend [Ctrl+G au shell dans VS Code](docs/depannage.md#ctrlg) ; `hub keys windows-terminal`, une touche qui ouvre le choix [dans un nouvel onglet](docs/dossiers-et-wave.md#une-touche-dans-windows-terminal) |
| `hub update` | Installe la dernière version ; `--check` dit seulement s'il y en a une |
| `hub stats` | Compte les choix par jour et par shell, pour savoir si l'outil sert. `--never` liste les recettes jamais choisies, `--prune 90` oublie ce qui a plus de 90 jours |

`hub <commande> --help` donne les options de chaque commande et des exemples.

## Les scripts

`hub script` montre tes 20 dernières commandes. Tu donnes les numéros dans l'ordre voulu (`3 5-7`), tu gardes ou non les
paramètres proposés, tu dis ce que fait le script, et il est enregistré avec tes recettes. `hub script git` ne montre
que les commandes qui contiennent ce mot ; `--session build` prend celles qui ont tourné sans erreur dans une
[session](docs/sessions.md).

Le script se retrouve par Ctrl+G, avec le mot « script » ou ceux de son intention. Le hub demande les paramètres et pose
toutes les étapes sur la ligne : tu les lis, puis tu appuies sur Entrée. Une étape qui échoue arrête la suite.
`hub script --list` liste les scripts, `hub edit <id>` en change les étapes, `hub rm <id>` en supprime un.

## Réglages

Ce sont des variables d'environnement, toutes facultatives.

| Variable | Effet |
| --- | --- |
| `HUB_LANG` | `fr` met l'aide et les messages de `hub` en français ; sans elle, l'anglais. `hub explain` répond aussi dans cette langue, ou sans elle dans celle du système. Seules les erreurs sur une option mal écrite restent en partie en anglais. Pour tous les shells de Windows : `setx HUB_LANG fr`, puis un nouveau terminal |
| `HUB_HOME` | Le dossier du hub, à la place de `~/.hub` |
| `HUB_SHELL` | Le shell pour lequel écrire, quand `--shell` n'est pas donné |
| `HUB_BRAIN` | `off` : le sélecteur ne montre pas le lot en cours du Brain |
| `HUB_FOCUS` | `off` : le sélecteur ne montre pas la tâche en cours dans App Focus |
| `HUB_PICKER` | `fzf`, `builtin` (le sélecteur intégré) ou `list` (la liste numérotée) impose la façon de choisir |
| `HUB_OUTPUT_DAYS` | Combien de jours garder les [sorties des sessions](docs/sorties.md#effacer) : 30 sans elle, `0` pour ne rien garder |
| `HUB_TEAM_STORES` | Des dossiers de recettes d'équipe, lus en plus des tiens |
| `HUB_TEAM_COMMANDS` | `1` laisse les recettes d'équipe et de projet lancer leur commande `choices_from` |
| `HUB_TRANSLATOR`, `HUB_MODEL` | Le traducteur et son modèle : voir [Traduire une recette](#traduire-une-recette) |

## Format d'une recette

L'essentiel est ici ; tous les champs et les pièges de YAML sont dans
[Écrire une recette](docs/ecrire-une-recette.md).

```yaml
- id: port-listen
  intent: Voir qui écoute sur un port
  tags: [réseau, port]
  params:
    port: {default: "8080", help: Numéro du port}
  variants:
    bash: ss -ltnp | grep ':{{port}} '
    pwsh: Get-NetTCPConnection -LocalPort {{port}} -State Listen
    cmd: netstat -ano | findstr LISTENING | findstr :{{port}}
  verified: [pwsh]
```

- `variants` accepte `any`, `bash`, `zsh`, `fish`, `pwsh`, `cmd` et `nu`. `any` vaut pour tous les
  shells ; zsh et fish retombent sur `bash` quand ils n'ont pas leur propre écriture.
- `{{nom}}` est un paramètre. Les autres accolades (bloc PowerShell, gabarit `{{.Names}}` de Docker)
  restent telles quelles.
- `quote: true` sur un paramètre (un chemin, une adresse) met sa valeur entre guillemets quand le shell la
  couperait : un espace, un `&`. Une valeur déjà écrite pour le shell (guillemets, échappement, expression)
  reste telle quelle ; une adresse, souvent collée d'ailleurs, est toujours prise comme du texte, `$` compris.
  Le paramètre reçoit donc un seul chemin ; pour en donner deux, écris leurs guillemets :
  `"a.log" "b.log"`. À ne pas mettre sur un paramètre qui attend plusieurs mots, comme la commande d'un alias.
  Dans une écriture PowerShell, un paramètre suivi de texte se met entre guillemets dans la recette :
  `"{{path}}\*.log"`.
- `verified` liste les shells où quelqu'un a vu la commande marcher. Une recette non vérifiée
  l'annonce au moment du choix.
- `danger: true` marque une commande qui supprime ou écrase.

## Les recettes d'un projet

Un projet est le dépôt git du dossier courant. Le hub en tient compte de deux façons :

- **Le classement.** À recherche égale, ce que tu as déjà choisi dans ce projet passe en premier, puis le reste.
- **Ses propres recettes.** Un dépôt peut garder les siennes dans `.hub/`, à sa racine. Elles ne se montrent que
  dans ce projet, marquées `@nom-du-projet`, et passent devant une autre recette du même `id`.

```
hub add serve "Démarrer le site" --any "npm run dev" --project
git add .hub
```

`hub edit`, `hub mv` et `hub rm` modifient alors le fichier du projet, que tu relis et envoies avec git.

Les recettes d'un dépôt cloné ont pu être écrites par n'importe qui. Le hub ne les lit donc qu'après
`hub project trust`, qui les affiche ; `hub project ignore` les écarte. Ton accord vaut pour ce dossier sur cette
machine, y compris pour les recettes qui arrivent plus tard par `git pull`.

## Le lot en cours

Le sélecteur montre, sous la recherche, le lot en cours dans le [Brain](https://github.com/RoJLD/brain) :

```
hub> port▏  4 sur 71 · ↑↓ bouger · Entrée choisir …
  maison: Réparer la lampe · Wave s9
```

C'est l'item que nomme la branche git courante (`wi-fix-lamp`, `claude/fix-lamp`), sinon ce qui est en cours, puis la
première vague pas encore close. Le hub cherche d'abord `notes/graph` dans le dépôt courant, puis dans ton Brain
personnel, que nomme `~/.brain/personal.json`. Il lit ces fichiers et n'y écrit jamais ; rien n'en est copié ni envoyé.
Dans un Brain de plus de 60 fichiers, les items en cours ne sont pas listés : seules la branche et la vague comptent.
`hub lot` montre la même chose en détail, et `HUB_BRAIN=off` retire la ligne. Sans Brain, rien ne change.

## Les recettes de tldr

[tldr-pages](https://tldr.sh) est un recueil d'exemples courts pour des milliers de commandes. `hub tldr tar` télécharge
la page de `tar` et en fait des recettes, en français quand la page est traduite et que `HUB_LANG` ou `--lang` le
demande, sinon en anglais. Tu nommes les pages une à une, pour que le choix de Ctrl+G reste court. `hub tldr` seul liste
celles que tu as prises.

- Elles vivent dans `~/.hub/team/tldr`, à part des tiennes : `hub sync` ne les envoie pas, `hub stats --gate` ne les
  compte pas comme ajoutées par toi, et `hub translate --all` les laisse de côté. `hub edit <id>` en fait une à toi.
- Une page dit pour quel système elle vaut, pas pour quel shell. Le hub ne propose une commande à PowerShell ou à cmd
  que si elle s'y lit pareil, et seulement quand son programme est installé. C'est une estimation : aucune n'est
  vérifiée, et le choix le rappelle.
- Les pages sont l'œuvre des contributeurs de tldr-pages, sous
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Ce dépôt n'en contient aucune ; chaque recette
  importée nomme sa page et cette licence dans ses `notes`. Garde-les si tu la transmets.

## Traduire une recette

`hub translate tail-follow --to cmd` envoie l'intention et les écritures connues à un modèle,
affiche sa proposition et demande une confirmation. Rien n'est enregistré sans un « y », et une
écriture enregistrée reste non vérifiée jusqu'à `hub verify`. « n » refuse pour de bon : la proposition est notée
dans `~/.hub/refused.jsonl` et ne revient plus, sauf avec `--retry`. Entrée la laisse pour plus tard.

Une proposition est refusée d'office si elle perd un paramètre, en invente un, ressemble à un secret, contient des
caractères invisibles, ou si le shell visé est installé et ne sait pas la lire. Si elle semble supprimer, écraser ou
arrêter quelque chose, le hub le dit et marque la recette `danger` ; cette alerte est une estimation, pas une
garantie. `--dry-run` imprime la proposition sans rien écrire.

`hub ask` et `hub explain` passent par le même modèle. Une demande qui semble contenir un secret ne lui est pas
envoyée. Le traducteur se choisit avec `--with` ou la variable `HUB_TRANSLATOR` :

| Valeur | Ce qui est appelé |
| --- | --- |
| `anthropic` | L'API Claude par le SDK officiel : `pip install "shell-hub[anthropic]"`, puis `ant auth login` ou `ANTHROPIC_API_KEY` ([CLI ant](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)). Modèle `claude-opus-5-6`, modifiable par `HUB_MODEL`. |
| `ollama run <modèle>` | Un modèle local, sans compte ni réseau |
| `claude -p` | Claude Code en mode non interactif |
| toute autre commande | Elle reçoit la demande sur son entrée et répond sur sa sortie |

Sans réglage, `hub` prend `anthropic` si le SDK est installé, sinon `claude -p` s'il est présent.
Avec `anthropic`, le repli automatique vers un autre modèle en cas de refus est activé, et
`claude-opus-5-6` demande une conservation des données de 30 jours côté compte.

## Secrets

Une écriture qui ressemble à un secret (jeton, mot de passe, clé) est refusée par `hub add` et
signalée par `hub check`. Une commande qui nomme son secret sans le contenir (`--token $TOKEN`,
`{{password}}`) est acceptée. `hub history` écarte les lignes qui semblent contenir un secret avant de
compter. Le journal d'usage (`~/.hub/usage.jsonl`) ne garde que la date, l'identifiant de la recette, le
shell et le nom du dépôt git où le choix a été fait.

## État

- La CI tourne sous Linux, Windows et macOS : la suite `pytest`, puis la plupart des recettes de départ exécutées
  pour de bon dans bash, Git Bash, Windows PowerShell 5.1, PowerShell 7, cmd, zsh et fish. Celles qui y ont marché sont
  marquées vérifiées, shell par shell.
- `hub check` donne, pour chaque shell, le nombre de recettes vérifiées.
- Ctrl+G est essayé par la CI dans un vrai terminal : bash et zsh sous Linux et macOS, fish et Nushell sous
  Linux, PowerShell 5.1 et 7, Git Bash (dans Windows Terminal et dans sa propre fenêtre), cmd avec Clink et WSL sous
  Windows. `hub doctor` dit ce que la machine et le shell
  offrent au hub, et quel profil charge le raccourci.
- Sous WSL, `hub` s'installe à part, dans le Python de la distribution.

## Tests

```
pip install -e ".[dev]"
pytest
```

## Travailler à plusieurs lots

Le travail est découpé en lots qui avancent en parallèle sans toucher aux mêmes fichiers : une commande par
fichier dans `src/shell_hub/commands/`, un fichier de tests par domaine, une note de changement par lot dans
`changes/`. Les règles sont dans [CONTRIBUTING.md](CONTRIBUTING.md), l'inventaire dans `notes/graph/nodes/`.

## Cadrage et suivi

La thèse, la vision et les jalons sont dans `docs/specs/2026-12-25-shell-hub-vision.md`. Les jalons,
les items, les décisions et les hypothèses vivent dans `notes/graph` et `notes/decisions.md`, au
format du Brain (`research_graph`). Le tableau `notes/kanban_graph.md` et la feuille de route
`notes/roadmap_graph.md` sont générés : `research_graph --store notes/graph --repo-root . kanban --write`.

## Licence

[MIT](LICENSE).
