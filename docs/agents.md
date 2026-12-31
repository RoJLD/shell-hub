# Suivre les agents

`hub agents` montre les agents Claude Code de cet ordinateur, ceux qui t'attendent en premier.

```
t'attend : une autorisation  migration-base  12 min  boutique  claude attach 7c5dcf5d
travaille                    boutique-a9     3 min   boutique  hub sessions open boutique
a fini                       notes-3f        2 h     notes
```

Chaque ligne donne l'état, le nom, le temps depuis le démarrage, le projet (le dépôt git, sinon le dossier) et la
commande qui mène à l'agent quand il y en a une : sa [session du hub](sessions.md) s'il y tourne, ou `claude attach`
s'il est en arrière-plan. Un agent ouvert dans un simple terminal n'en a pas : il est dans sa fenêtre.

| État | Ce qu'il veut dire |
|---|---|
| `t'attend` | Il ne peut pas continuer sans toi ; la suite dit pourquoi : une autorisation, une réponse |
| `en erreur` | Un agent en arrière-plan s'est arrêté sur une erreur |
| `travaille` | Il est en train de répondre ou d'agir |
| `a fini` | Un agent en arrière-plan a terminé ce qui était demandé |
| `au repos` | Un agent dans un terminal attend ta prochaine demande |
| `arrêté` | Un agent en arrière-plan a été arrêté |

Ceux qui sont terminés et ont plus d'un jour sont seulement comptés ; `--all` les montre.

## Être prévenu

`hub agents --watch` garde la liste à l'écran, à jour toutes les trois secondes. Quand un agent se met à attendre, il
sonne et affiche une notification de Windows (ou de Linux, si `notify-send` est installé). Il prévient une fois par
attente, et pas pour les agents qui attendaient déjà à son lancement. Ctrl+C le quitte. Une fois fermé, il ne prévient plus.

Rien ne s'affiche ? Dans Windows, regarde si « Ne pas déranger » est actif, et si les notifications de Windows
PowerShell sont autorisées : elles arrivent sous ce nom.

## Savoir ce qu'un agent a lancé

```powershell
hub agent-log on                      # une seule fois : garde les commandes de Claude Code
hub output --agents                   # les dernières, avec leur code de retour
hub output --agents --session travail # seulement celles d'une session du hub
hub output --agents --failed          # celles qui ont échoué
hub output --show 42                  # toute la sortie de la commande 42
```

`hub agent-log on` ajoute un hook aux réglages de Claude Code (`~/.claude/settings.json`, dont une copie reste à côté).
À la fin de chaque commande de ses outils Bash et PowerShell, Claude Code la donne au hub, sans l'attendre.
`hub agent-log off` retire ce hook et rien d'autre. Tous les agents Claude Code de l'ordinateur sont suivis ; ceux qui
ne tournent pas dans une session du hub ont `-` à la place de son nom.

Ce qu'un agent lance dans une session par [`hub mcp`](#donner-une-session-à-un-agent) y est aussi, sans ce hook.

Ces commandes sont rangées avec celles de tes [sessions](sorties.md) : même durée, même filtre des secrets, même façon
d'effacer. `hub output` seul ne montre que les tiennes.

Ce qui n'y est pas : une commande refusée ou encore en cours, les fichiers que l'agent modifie sans passer par une
commande, et le code de retour d'une commande laissée en arrière-plan. C'est un aide-mémoire, pas une preuve : un agent
peut lancer un script, et seul le script est noté.

## Donner une session à un agent

Sous Windows, un agent peut travailler dans une [session](sessions.md) que tu regardes, au lieu d'un shell caché. Pour
Claude Code, une fois pour tous tes projets :

```
claude mcp add --scope user hub -- hub mcp
```

Demande-lui ensuite, par exemple, « lance le serveur dans une session du hub ». Une fenêtre s'ouvre, tu vois ce qu'il
tape, et tu peux y taper aussi : un mot de passe, une réponse, Ctrl+C. La session continue quand la fenêtre se ferme ou
quand l'agent s'arrête.

| Outil | Ce que l'agent peut faire |
|---|---|
| `list_sessions` | Voir la liste des sessions |
| `open_session` | Ouvrir une session dans une fenêtre, ou remontrer une des siennes |
| `run_command` | Y lancer une commande ; il reçoit son code de retour et ce qu'elle a écrit |
| `read_session` | Lire ce que montre une session, sans la retirer de sa fenêtre |
| `send_keys` | Répondre à une question, choisir dans un menu, arrêter avec Ctrl+C |
| `close_session` | Fermer une session |
| `propose_command` | Te laisser une commande dans Ctrl+G, avec sa raison, [sans la lancer](#les-commandes-qui-tattendent) |
| `list_proposals` | Lire ce que tu as fait de ses propositions |

- **Il ne tape que dans les sessions ouvertes par un agent**, jamais dans les tiennes, et ne ferme pas les tiennes. Il peut
  les lire.
- **Il ne tape que si une fenêtre montre la session.** Fermée, il doit d'abord la rouvrir.
- **Les secrets sont laissés de côté** dans ce qu'il lit, avec le filtre de [`hub output`](sorties.md). C'est un filet,
  pas un mur : un secret qui ressemble à un mot ordinaire passe, et part alors chez le fournisseur du modèle.
- **Claude Code te demande avant d'utiliser chaque outil**, selon tes réglages. Tu peux autoriser d'avance ceux qui
  lisent et garder la question pour `mcp__hub__run_command` et `mcp__hub__send_keys`.

Une session d'agent s'appelle par défaut comme le dossier, suivi de `-agent`. Le hub suit les commandes dans PowerShell,
Git Bash et bash sous WSL. Une session ouverte par une version du hub antérieure à `hub mcp` ne peut pas être lue :
ferme-la et rouvre-la.

## Les commandes qui t'attendent

Ctrl+G montre, au-dessus de tes recettes, les commandes que d'autres ont préparées pour toi :

```
  T'ATTENDENT (4 sur 9 ; tape « attend » pour tout voir)
     git push origin fix-lampe  · claude-code  · « tests verts »
     Quelle lampe acheter  · maison  · une décision, 2 min
  RECETTES
> ✓  Voir ce qui écoute sur un port  [port-listen]
```

Entrée pose la commande sur ta ligne, dans le bon dossier (`cd … &&` devant quand tu es ailleurs). C'est toujours toi qui la
lances. La sélection commence sur tes recettes : monte avec la flèche pour prendre une commande qui t'attend, et lis-la avant
de la lancer. `!` signale qu'elle semble supprimer ou écraser ; son absence ne prouve rien.

**Les propositions des agents.** Un agent en laisse une avec l'outil `propose_command` de
[`hub mcp`](#donner-une-session-à-un-agent), ou avec :

```
hub propose "git push origin fix-lampe" --why "tests verts"
```

Ctrl+X la refuse, et l'agent peut lire ta réponse. Une commande sur plusieurs lignes, avec des caractères cachés ou qui
semble contenir un secret n'est pas acceptée. Une proposition s'efface après sept jours.

**La file du [Brain](https://github.com/RoJLD/brain).** Ses décisions, ses actions et ses messages y sont quand une commande
y répond. Pour une décision, le hub te demande l'option. Pour une action dont le Brain ne connaît pas la commande, celle qui
est posée dit seulement que c'est fait : fais-la d'abord. Le hub lit la file derrière le sélecteur, au plus toutes les dix
minutes et après une commande choisie, donc ce que tu vois peut dater un peu. `HUB_BRAIN=off` l'arrête.

```powershell
hub waiting                # ce qui t'attend
hub waiting --all          # aussi ce que tu as pris ou refusé
hub waiting refresh        # relit la file du Brain maintenant
hub waiting back 3fa2c1    # remet une proposition que tu as prise ou refusée
```

## Pour un autre programme

`hub agents --json` donne la même liste à un tableau de bord ou à un script : `state` vaut `waiting`, `failed`,
`working`, `done`, `idle` ou `stopped`, et `session` nomme la session du hub.

## Dans le cockpit du Brain

Le cockpit du [Brain](https://github.com/RoJLD/brain) (`brain tui`) peut montrer les agents et les
[sessions](sessions.md) dans un onglet « Shells ». Dans le `projects.yaml` de ton Brain, ajoute ce projet, avec le
chemin d'un dossier qui existe :

```
shell-hub: {root: ../shell-hub, title: Un hub pour tous les shells, plugin: "brain.shellhub:main"}
```

Il faut une version du Brain qui a `brain.shellhub`, et `hub` dans le PATH. La liste est relue toutes les cinq minutes
et avec la touche `r` : pour être prévenu d'une attente, garde `hub agents --watch`.

## Limites

- Claude Code seulement, dans une version qui connaît `claude agents --json`. C'est lui qui donne ces états : le hub ne
  lit pas ses fichiers, et ne change ses réglages que par `hub agent-log`.
- Les agents lancés dans WSL ont leur propre liste : lance `hub agents` dans WSL pour les voir.
- Une attente de moins de trois secondes peut passer inaperçue.
