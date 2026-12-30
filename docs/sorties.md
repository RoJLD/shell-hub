# Retrouver une commande et sa sortie

Dans une session ouverte par `hub sessions`, le hub garde chaque commande, son dossier, son code de retour et ce
qu'elle a écrit. `hub output` les retrouve, depuis n'importe quel terminal.

```powershell
hub output                      # les dernières commandes, avec leur code de retour
hub output refused 5432         # celles qui contiennent ces mots, ou les ont écrits
hub output --failed --since 1   # ce qui a échoué depuis un jour
hub output --show 42            # toute la sortie de la commande 42
hub output --last               # toute la sortie de la dernière commande terminée
```

Une recherche ne tient compte ni des accents ni de la casse. `--session travail` se limite à une session, `--top 50`
en montre plus.

`--agents` montre ce que les agents ont lancé, à la place de ce que tu as tapé : voir
[Savoir ce qu'un agent a lancé](agents.md#savoir-ce-quun-agent-a-lancé).

- [Ce qui est gardé](#ce-qui-est-gardé)
- [Les secrets](#les-secrets)
- [Effacer](#effacer)
- [Limites](#limites)

## Ce qui est gardé

- Dans PowerShell 5.1 et 7, Git Bash et bash sous WSL. Dans un autre programme ou un autre shell, rien.
- Le texte, sans les couleurs, tel qu'il se lisait : une barre de progression ne laisse que son dernier état, et un
  programme plein écran (vim, less) ne laisse rien.
- Le début d'une sortie très longue (100 000 caractères) et sa fin (400 000). Le nombre de lignes perdues entre les
  deux est indiqué.
- Une commande qui tourne encore est relue toutes les dix secondes : la sortie d'un serveur de développement se
  cherche pendant qu'il tourne.

## Les secrets

Tout reste sur ce PC, dans `%LOCALAPPDATA%\shell-hub\sessions\records`, hors du dossier `~/.hub` que `hub sync`
publie. Avant d'écrire, le hub écarte :

- chaque ligne qui semble contenir un secret : jeton connu, mot de passe, clé privée, variable dont le nom le dit ;
- toute la sortie d'une commande faite pour montrer un secret, comme `gh auth token` ou `cat .env` ;
- une commande qui contient elle-même un secret, et sa sortie ;
- une commande tapée après une espace : c'est ta façon de dire « ne retiens pas ça ».

**Ce filtre n'attrape pas tout.** Un mot de passe affiché seul sur une ligne ressemble à n'importe quel mot. Si tu en
vois passer un, efface la commande. À l'inverse, il écarte parfois une ligne sans secret : `hub output --show` indique
où.

## Effacer

- Une commande est effacée au bout de 30 jours. Pour changer : `setx HUB_OUTPUT_DAYS 7`, puis un nouveau terminal ;
  les sessions déjà ouvertes gardent l'ancienne durée. `0` ne garde rien.
- Au-delà de 200 millions de caractères en tout, les plus anciennes partent d'abord.
- `hub output --forget 42` efface une commande et sa sortie, `hub output --forget all` efface tout.

L'effacement a lieu quand une session tourne ou quand tu lances `hub output`.

## Limites

- Le code de retour de PowerShell est celui du dernier programme lancé ; une erreur de PowerShell lui-même donne 1.
- Un shell lancé dans la session (`bash` tapé dans PowerShell, `ssh`) compte pour une seule commande.
- Une commande coupée par la fin de la session est marquée « interrompue ».
- Avant Windows 11 24H2, chaque commande attend un dixième de seconde de plus : la console de ces versions peut
  annoncer la fin d'une commande avant d'avoir dessiné sa sortie.
