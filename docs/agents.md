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
  change pas ses réglages et ne lit pas ses fichiers.
- Les agents lancés dans WSL ont leur propre liste : lance `hub agents` dans WSL pour les voir.
- Une attente de moins de trois secondes peut passer inaperçue.
