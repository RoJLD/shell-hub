# Écrire une recette

Une recette est une intention avec une écriture par shell. Les tiennes vivent dans des fichiers YAML du dossier
`~/.hub/recipes` (ou `$HUB_HOME/recipes`), ton magasin. Le hub en lit tous les fichiers `.yaml`, sous-dossiers
compris.

Quand un `id` existe à plusieurs endroits, le premier gagne :

1. le [projet](../README.md#les-recettes-dun-projet) courant : `.hub/` dans son dépôt git, si tu l'as accepté ;
2. ton magasin ;
3. les magasins d'équipe : chaque dossier de `~/.hub/team/`, puis ceux de `HUB_TEAM_STORES` ;
4. les recettes de départ, dans le paquet installé.

Le hub ne modifie jamais les deux derniers, sauf `~/.hub/team/tldr`, que remplit
[`hub tldr`](../README.md#les-recettes-de-tldr).

`hub edit <id>` ouvre une recette dans ton éditeur. Si elle vient d'une équipe ou des recettes de départ, ta
version est enregistrée dans ton magasin et passe devant. `hub rm <id>` supprime une recette à toi et cache les
autres ; `hub rm --undo <id>` remontre une recette cachée.

## La plus courte

```yaml
format: 2
recipes:
- id: git-last
  intent: Voir le dernier commit
  variants:
    any: git show --stat HEAD
```

Les exemples suivants ne montrent que la liste, sans les deux premières lignes. Un fichier sans elles est lu aussi,
et le hub les ajoute la prochaine fois qu'il l'écrit.

`id`, `intent` et au moins une écriture suffisent. La même recette depuis le terminal :

```
hub add git-last "Voir le dernier commit" --any "git show --stat HEAD"
```

`hub add` écrit dans `local.yaml` ; `--file travail` écrit dans `travail.yaml`. `--last` prend la dernière commande
tapée au lieu de te la faire réécrire. Le texte `help` d'un paramètre s'ajoute ensuite avec `hub edit`.

Toute commande qui modifie une recette réécrit son fichier entier : les commentaires YAML sont perdus.

## Une recette complète

```yaml
- id: search-in-logs
  intent: Chercher un mot dans les journaux d'un dossier
  tags: [journal, chercher]
  params:
    word: {help: Mot cherché}
    path: {default: ., help: Dossier, quote: true}
  variants:
    bash: grep -n "{{word}}" {{path}}/*.log
    pwsh: Select-String -Path "{{path}}\*.log" -Pattern "{{word}}"
    cmd: findstr /n /c:"{{word}}" "{{path}}\*.log"
  notes: Ne descend pas dans les sous-dossiers.
```

## Les champs

| Champ | Obligatoire | Contenu |
| --- | --- | --- |
| `id` | oui | Lettres minuscules sans accent, chiffres et tirets. Unique dans ton magasin. |
| `intent` | oui | Ce que la personne veut faire, en une phrase. C'est ce que la recherche lit en premier. |
| `variants` | oui | Une écriture par shell. |
| `tags` | non | Des mots de plus pour la recherche : synonymes, nom de l'outil. |
| `aliases` | non | D'autres noms acceptés à la place de l'`id`. |
| `see_also` | non | Les `id` de recettes voisines. |
| `needs` | non | Les programmes que la commande appelle : voir [Les programmes nécessaires](#les-programmes-nécessaires). |
| `params` | si une écriture en utilise | Un bloc par paramètre. |
| `verified` | non | Les shells où quelqu'un a vu la commande marcher. `hub verify` le remplit. |
| `danger` | non | `true` si la commande supprime ou écrase. Le choix le rappelle avant de poser la commande. |
| `notes` | non | Une limite ou une condition. Affichée par `hub show`, et au choix si la recette n'est pas vérifiée. |

Un champ inconnu est refusé, ce qui attrape les fautes de frappe.

## Les écritures

Les clés possibles sont `any`, `bash`, `zsh`, `fish`, `pwsh`, `cmd` et `nu`. Chaque shell prend la première
écriture présente dans son ordre :

| Shell | Ordre |
| --- | --- |
| bash | `bash`, `any` |
| zsh | `zsh`, `bash`, `any` |
| fish | `fish`, `bash`, `any` |
| PowerShell | `pwsh`, `any` |
| cmd | `cmd`, `any` |
| Nushell | `nu`, `any` |

`any` convient aux programmes qui s'écrivent pareil partout, comme `git` ou `docker`. Une écriture `pwsh`
doit marcher dans Windows PowerShell 5.1 et dans PowerShell 7 : `&&`, par exemple, n'existe pas dans la 5.1.
Un shell sans écriture ne propose pas la recette ; `hub missing --shell cmd` donne la liste de ces trous.

Une écriture peut ne valoir que pour un système : `bash@linux`, `bash@macos`, `bash@windows` (Git Bash). Elle passe
avant l'écriture simple du même shell. Laissée vide, elle dit que la recette n'existe pas sur ce système.

```yaml
- id: file-size
  intent: Voir la taille d'un fichier en octets
  params:
    file: {help: Fichier, quote: true}
  variants:
    bash: stat -c %s {{file}}
    bash@macos: stat -f %z {{file}}
    pwsh: (Get-Item {{file}}).Length
```

## Les scripts

Une écriture donnée en liste est un script : une commande par étape, dans l'ordre. Une étape qui échoue arrête la suite.

```yaml
- id: site-deploy
  intent: Mettre le site en ligne
  tags: [script]
  params:
    branch: {default: main, help: Branche}
  variants:
    pwsh:
    - git pull origin {{branch}}
    - npm run build
    bash:
    - git pull origin {{branch}}
    - npm run build
```

`hub script` en écrit un à partir de commandes déjà lancées. Un script veut un shell précis, pas `any` : chacun a sa
façon de s'arrêter à un échec, que `hub show` montre. Mets entre guillemets une étape qui contient `: `. Un fichier qui
contient un script est au format 3, qu'un hub plus ancien refuse de lire en demandant une mise à jour : si tu partages
ton magasin entre plusieurs machines, mets-y d'abord le hub à jour partout.

## Les programmes nécessaires

`needs` nomme les programmes que la commande appelle. `hub find` met de côté une recette dont le programme n'est pas
installé, et `--all` la montre quand même. Donne une liste si elle vaut pour toutes les écritures, ou une liste par
écriture :

```yaml
- id: json-pretty
  intent: Afficher un fichier JSON mis en forme
  needs: {bash: jq}
  params:
    file: {help: Fichier JSON, quote: true}
  variants:
    bash: jq . {{file}}
    pwsh: Get-Content -Raw {{file}} | ConvertFrom-Json | ConvertTo-Json -Depth 20
```

## Les paramètres

Un paramètre s'écrit `{{nom}}`, sans espace, en minuscules, chiffres et `_`, et commence par une lettre ou `_`.
Tout le reste entre accolades reste tel quel, comme `{{.Names}}` pour Docker ou un bloc PowerShell. Un
paramètre utilisé doit être déclaré dans `params`, et un paramètre déclaré doit être utilisé.

| Clé | Effet |
| --- | --- |
| `default` | Valeur prise quand on répond par Entrée. Sans elle, une réponse est exigée. |
| `help` | Texte affiché à côté du nom quand le hub pose la question. |
| `quote` | `true` pour un chemin ou une adresse : la valeur est mise entre guillemets si le shell la couperait. |
| `choices` | Les seules valeurs acceptées : `[debug, info, error]`. |
| `choices_from` | Une commande, sans tube ni variable, dont chaque ligne est une valeur à proposer. |

`choices` et `choices_from` s'excluent. Au choix, les valeurs sont numérotées : on tape le numéro ou la valeur. Avec
`choices`, toute autre valeur est refusée ; avec `choices_from`, elle est acceptée. La commande d'une recette d'équipe
ou de projet n'est lancée que si `HUB_TEAM_COMMANDS` vaut `1`. `hub add` prend `--choices`, `--choices-from` et `--quote`.

Mets entre guillemets une valeur par défaut que YAML pourrait changer : `default: "no"` et non `default: no`,
que YAML lit comme « faux ».

Avec `quote: true`, `{{path}}` reçoit un seul chemin et n'a pas besoin de guillemets dans la recette. Deux cas :

- Un paramètre suivi de texte, dans PowerShell ou cmd, se met entre guillemets dans la recette :
  `"{{path}}\*.log"`. Le hub n'en ajoute alors pas d'autres.
- Un paramètre qui attend plusieurs mots, comme les options d'une commande, ne prend pas `quote`.

Un paramètre sans `quote` est posé exactement comme on le tape.

## Les pièges de YAML

| L'écriture contient | Problème | Solution |
| --- | --- | --- |
| `: ` ou ` #` | YAML y voit une clé ou un commentaire | Entourer toute l'écriture de `'…'` |
| `{`, `[`, `&`, `*`, `!`, `%`, `@`, `"` au début | YAML y voit sa propre syntaxe | Entourer de `'…'` |
| `'` dans une écriture entourée de `'…'` | Elle ferme le texte | La doubler : `''` |
| `\` dans une écriture entourée de `"…"` | YAML l'interprète | Préférer `'…'` |
| Plusieurs lignes | Elles seraient jointes | Un bloc `\|-` |

Un ` #` au milieu d'une écriture est le plus sournois : la fin de la commande disparaît sans erreur.

```yaml
- id: disk-free
  intent: Voir la place libre sur les disques
  variants:
    bash: df -h
    pwsh: |-
      Get-PSDrive -PSProvider FileSystem |
        Select-Object Name, Used, Free
- id: commit-count
  intent: Compter les commits de chaque auteur
  variants:
    any: 'git shortlog -sn HEAD # du plus actif au moins actif'
```

Enregistre le fichier en UTF-8. Dans Windows PowerShell 5.1, `>` et `Set-Content` écrivent dans un autre
encodage : voir le [dépannage](depannage.md#encodage).

## Pas de secret

Un jeton, un mot de passe ou une clé n'a rien à faire dans une recette : fais-en un paramètre, ou lis-le d'une
variable d'environnement. `hub add` refuse une écriture qui y ressemble et `hub check` la signale. Cette
détection repose sur des motifs connus et peut en laisser passer.

## Vérifier

1. `hub check` dit ce qui ne va pas, fichier par fichier, et compte les recettes par shell.
2. `hub show search-in-logs --shell cmd -p word=erreur` imprime la commande remplie sans la lancer.
3. Lance la commande toi-même, puis note qu'elle marche : `hub verify search-in-logs --shell cmd`.

`verified` parle d'un shell précis. Une recette vérifiée dans bash ne l'est pas dans zsh, même si zsh emprunte
l'écriture de bash. `hub edit` retire la marque d'une écriture que tu changes. Si tu modifies le fichier
toi-même, retire-la avec `hub verify search-in-logs --shell cmd --undo`.

## Partager

`hub export --tag journal -o journal.yaml` écrit des recettes dans un fichier, et `hub import journal.yaml` les
ajoute ailleurs, sans remplacer celles qui y sont déjà. Rien n'est marqué vérifié à l'arrivée.

Pour retrouver ton magasin sur plusieurs machines, `hub sync` le garde dans un dépôt git privé. Il cherche les
secrets avant d'envoyer et refuse un dépôt que tout le monde peut lire.
