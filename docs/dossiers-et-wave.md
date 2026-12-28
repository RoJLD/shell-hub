# Dossiers et Wave Terminal

- [Aller dans un dossier avec Ctrl+O](#aller-dans-un-dossier-avec-ctrlo)
- [Un bouton dans Wave Terminal](#un-bouton-dans-wave-terminal)
- [Une touche dans Windows Terminal](#une-touche-dans-windows-terminal)

## Aller dans un dossier avec Ctrl+O

[yazi](https://yazi-rs.github.io) parcourt les dossiers, [zoxide](https://github.com/ajeetdsouza/zoxide) retient ceux
où tu vas. Ctrl+O les relie à ta ligne de commande : tu choisis un dossier, le hub écrit le `cd`, et c'est toi qui
appuies sur Entrée.

Sous Windows :

```powershell
winget install sxyazi.yazi
winget install ajeetdsouza.zoxide
```

Puis une ligne dans le profil, après celle de Ctrl+G :

| Shell | Ligne à ajouter | Fichier |
| --- | --- | --- |
| PowerShell 5.1 et 7 | `Invoke-Expression (& hub go --init pwsh \| Out-String)` | `$PROFILE` |
| bash (Git Bash, WSL, Linux) | `eval "$(hub go --init bash)"` | `~/.bashrc` |
| zsh | `eval "$(hub go --init zsh)"` | `~/.zshrc` |

| Sur la ligne | Ctrl+O |
| --- | --- |
| Rien | Ouvre yazi dans le dossier courant |
| Un ou plusieurs mots, `shell hub` | Ouvre yazi dans le dossier le plus utilisé que zoxide connaît par ces mots |
| Un dossier, `src` ou `D:\projets` | Ouvre yazi dans ce dossier |
| Autre chose, par exemple une commande | Le dit, et laisse la ligne telle quelle |

Dans yazi, les flèches déplacent, `q` quitte et écrit le `cd` du dossier où tu es, `Q` quitte sans rien écrire.

Avec un seul des deux programmes, le raccourci sert encore : sans yazi, les dossiers de zoxide s'affichent en liste
numérotée ; sans zoxide, yazi s'ouvre seulement sur une ligne vide ou sur un dossier.

**Dans la fenêtre de Git Bash**, yazi ne peut pas s'ouvrir : le hub montre la liste de zoxide à la place. Pour avoir
yazi, ouvre Git Bash dans Windows Terminal.

**zoxide ne connaît encore rien.** `hub history --zoxide` imprime les lignes qui lui apprennent les dossiers de ton
historique. Pour qu'il retienne ensuite les nouveaux, il lui faut sa propre ligne dans le profil : voir
[son installation](https://github.com/ajeetdsouza/zoxide#installation).

**Je veux une autre touche.** Ajoute une ligne après celle du hub, ici pour Ctrl+B :
`Set-PSReadLineKeyHandler -Chord 'Ctrl+b' -ScriptBlock { Invoke-HubGo }` dans PowerShell, `bind -x '"\C-b": __hub_go'`
dans bash, `bindkey '^B' __hub_go` dans zsh. Évite Alt : Wave Terminal garde la plupart de ces touches pour lui.

## Un bouton dans Wave Terminal

Ctrl+G et Ctrl+O marchent dans un terminal de Wave comme ailleurs. En plus, un bouton de sa barre peut ouvrir un
nouveau terminal PowerShell directement sur le choix d'une recette ; la commande choisie attend sur la première ligne.

`hub wave` imprime ce bouton et n'écrit rien. Dans un terminal de Wave :

```powershell
hub wave
wsh editconfig widgets.json
```

Colle le texte dans le fichier qui s'ouvre. S'il contient déjà des boutons, ajoute seulement l'entrée `"hub"` à côté
des autres.

- Le bouton demande que le terminal par défaut de Wave soit PowerShell.
- Le choix ne s'ouvre qu'une fois par terminal : Wave ne le rouvre pas quand il restaure la fenêtre.
- Le bouton ouvre un nouveau terminal, car `wsh` n'a pas de commande pour écrire sur la ligne d'un terminal déjà
  ouvert. Dans celui-là, sers-toi de Ctrl+G.

## Une touche dans Windows Terminal

Ctrl+G et Ctrl+O marchent déjà dans Windows Terminal, qui les laisse au shell. Ils demandent une ligne libre : quand
l'onglet est occupé, par un serveur ou une longue commande, Ctrl+Maj+G ouvre le choix dans un nouvel onglet
PowerShell. La commande choisie y attend sur la première ligne.

`hub keys windows-terminal` imprime cette touche et n'écrit rien. Pour l'ajouter, clique sur la flèche à côté des
onglets, puis sur Paramètres et sur « Ouvrir le fichier JSON », et ajoute l'entrée à la liste `"actions"`.

- L'onglet s'ouvre dans le dossier de départ de ton profil par défaut, pas dans celui de l'onglet occupé.
- Pour une autre touche, change `"keys"`. Pour un volet à côté au lieu d'un onglet, remplace `"action": "newTab"` par
  `"action": "splitPane", "split": "auto"`.
