# shell-hub

Une mémoire de commandes favorites commune à tous les shells. Une recette est une intention
(« voir qui écoute sur un port ») avec son écriture pour chaque shell. Les recettes vivent en YAML
dans un dossier tenu dans git. `hub` les retrouve et pose la commande sur la ligne : il n'exécute
jamais rien lui-même.

C'est le premier pas du hub de shells : la mémoire de commandes seule, sans noyau de sessions.

## Installer

Python 3.10 ou plus récent.

```
pip install .
hub init
```

`hub init` écrit les recettes de départ dans `~/.hub/recipes` (ou `$HUB_HOME/recipes`) sans jamais
écraser un fichier présent. Pour garder le dossier dans git : `git -C ~/.hub init`.

## Le raccourci Ctrl+G

| Shell | Ligne à ajouter | Fichier |
| --- | --- | --- |
| PowerShell 5.1 et 7 | `Invoke-Expression (& hub shell-init pwsh \| Out-String)` | `$PROFILE` |
| bash (Git Bash, WSL, Linux) | `eval "$(hub shell-init bash)"` | `~/.bashrc` |
| zsh | `eval "$(hub shell-init zsh)"` | `~/.zshrc` |

Ctrl+G ouvre le choix. Ce qui est déjà tapé sur la ligne sert de recherche. `hub` demande les
paramètres, puis remplace la ligne par la commande : c'est toi qui appuies sur Entrée. Si `fzf` est
installé, il sert de liste ; sinon une liste numérotée s'affiche.

## Commandes

| Commande | Effet |
| --- | --- |
| `hub find port` | Cherche, sans tenir compte des accents ni de la casse |
| `hub show port-listen` | Montre une recette avec toutes ses écritures |
| `hub show port-listen --shell cmd -p port=3000` | Imprime la commande seule |
| `hub add <id> "<intention>" --bash "…" --pwsh "…" -p nom=défaut -t étiquette` | Ajoute une recette dans `local.yaml` |
| `hub verify <id>` | Note que la recette marche dans le shell courant |
| `hub check` | Valide le dossier de recettes |
| `hub history --shell pwsh` | Liste les commandes les plus tapées de l'historique, sans rien écrire |
| `hub stats` | Compte les choix par jour, pour savoir si l'outil sert |

## Format d'une recette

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
- `verified` liste les shells où quelqu'un a vu la commande marcher. Une recette non vérifiée
  l'annonce au moment du choix.
- `danger: true` marque une commande qui supprime ou écrase.

## Secrets

Une écriture qui ressemble à un secret (jeton, mot de passe, clé) est refusée par `hub add` et
signalée par `hub check`. `hub history` écarte ces lignes avant de compter. Le journal d'usage
(`~/.hub/usage.jsonl`) ne garde que la date, l'identifiant de la recette et le shell.

## État

- Testé sous Linux avec bash : la suite `pytest`, la liaison Ctrl+G de bash et 20 des écritures
  bash de départ.
- Pas encore testé : PowerShell, cmd, Git Bash et zsh. Les 37 recettes de départ sont donc toutes
  marquées non vérifiées.
- Sous Git Bash, Python pour Windows peut ne pas voir le terminal de mintty ; à vérifier sur place.

## Tests

```
pip install -e ".[dev]"
pytest
```

## Cadrage et suivi

La thèse, la vision et les jalons sont dans `docs/specs/2026-12-25-shell-hub-vision.md`. Les jalons,
les items, les décisions et les hypothèses vivent dans `notes/graph` et `notes/decisions.md`, au
format du Brain (`research_graph`). Le tableau `notes/kanban_graph.md` et la feuille de route
`notes/roadmap_graph.md` sont générés : `research_graph --store notes/graph --repo-root . kanban --write`.
