# Focus et quarts

## La tâche en cours dans App Focus

Quand une séance tourne dans App Focus, Ctrl+G montre sa tâche en haut, avec le temps qui reste et les commandes qui la
font avancer. Tape pour chercher : tes recettes reviennent.

Le hub lit deux fichiers que le connecteur d'App Focus garde sur cet ordinateur, dans `~/.focus-connector` (ou
`$FOCUS_CONNECTOR_HOME`). Il n'y écrit rien et n'appelle pas le réseau. Une séance ouverte sur le téléphone est vue aussi,
si elle passe par ce connecteur. `HUB_FOCUS=off` retire tout cela.

- Seules les vraies commandes sont montrées : quand le Brain dit « réponds dans la spec », il n'y a rien à poser.
- Une séance dont l'app a été fermée sans la finir reste affichée jusqu'à 15 minutes après sa fin prévue, ou
  12 heures si elle est en pause.

## Dérouler un quart

Un quart est une suite de gestes préparés, écrite dans une fiche. `hub shift` la déroule :

```
hub shift show deplacer-base.md     # lire les étapes, sans rien commencer
hub shift start deplacer-base.md    # confirmer ce qui doit être vrai, puis commencer
```

Ensuite, tout passe par Ctrl+G : il pose la commande de l'étape sur ta ligne, et tu appuies sur Entrée. Au Ctrl+G
suivant, il demande si la preuve attendue est là.

- **Oui** : il pose la commande suivante.
- **Non** : le quart s'arrête et plus rien n'est donné. `hub shift retry` reprend à la commande qui a échoué,
  `hub shift quit` met fin au quart.
- **Entrée seule** : rien ne change.

Le hub ne lance rien et ne juge pas la preuve : il ne voit pas ce que la commande a écrit, c'est toi qui réponds.

`hub shift` dit où tu en es. Le déroulé (étapes, réponses, heures, jamais les commandes) reste dans `~/.hub/shifts`.

## Écrire une fiche

Le format est celui du Brain, `brain shift check` : une fiche Markdown, avec ses données en tête. `min` est la durée, et
`stop` dit si l'on peut s'arrêter après l'étape.

````markdown
---
v: 1
id: deplacer-base
title: Déplacer la base sur le nouveau disque
class: light
requires: [labo-pc]
touches: [base]
watch_h: 0
after: []
tz: Europe/Paris
forbidden: ["02:30-05:30"]
block_word: Bloc
steps:
  - {id: bloc-1, min: 2, stop: true}
  - {id: bloc-2, min: 10, stop: true, wait_min: 5}
outside: ["Bloc retour"]
conditions: [{human: la sauvegarde de cette nuit est là}]
frozen: []
act: null
repo: null
---
## Bloc 1 : regarder

Exécutant : moi, depuis labo-pc

```powershell
Get-Service base
```

Attendu : Status vaut Running

## Bloc 2 : copier

```powershell
Copy-Item D:\base E:\base -Recurse
```

Attendu : aucune erreur, et E:\base existe

## Bloc retour : reprendre l'ancien disque
````

Dans chaque bloc, le hub lit :

| Dans la fiche | Ce qu'il en fait |
|---|---|
| Un bloc de code `powershell`, `bash`, `zsh`, `fish`, `cmd` ou `nu` | Une commande à poser. Il peut y en avoir plusieurs, données une à une |
| Une ligne `Attendu :` ou `Preuve :` (`Expected:`, `Proof:`), sous la commande ou en commentaire dedans | La preuve demandée |
| Une ligne `Exécutant :` ou `Qui :` (`Who:`) | Qui joue l'étape. Le hub l'affiche, sans vérifier |
| Un bloc de code sans langage, ou d'un autre langage | Pas une commande : c'est souvent une sortie |
| Aucun bloc de code | Un geste : il demande seulement s'il est fait |

Il suit aussi les données : il ne donne rien pendant les heures `forbidden` ni avant la fin de `wait_min`, et refuse une
fiche ou un fichier gelé dont l'empreinte a changé. Une fiche modifiée en cours de quart l'arrête aussi.

Vérifie une fiche avec `brain shift check fiche.md`, qui contrôle plus de choses. Les fiches écrites avant ce format, sans
ces données en tête, ne sont pas lues.

## Limites

- Un seul quart à la fois.
- Une condition qui nomme une sonde (`probe`) t'est posée comme une question : le hub ne lance pas les sondes.
- Le créneau n'est pas dans la fiche, le format du Brain le refuse : le hub vérifie seulement les heures interdites.
