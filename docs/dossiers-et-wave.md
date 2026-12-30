# Dossiers et Wave Terminal

- [Aller dans un dossier avec Ctrl+O](#aller-dans-un-dossier-avec-ctrlo)
- [L'arborescence à côté du terminal, avec Ctrl+T](#larborescence-à-côté-du-terminal-avec-ctrlt)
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

Puis une ligne dans le profil, après celle de Ctrl+G (`hub init` écrit ces fichiers) :

| Shell | Ligne à ajouter | Fichier |
| --- | --- | --- |
| PowerShell 5.1 et 7 | `. "$HOME/.hub/shell/go.ps1"` | `$PROFILE` |
| bash (Git Bash, WSL, Linux) | `. ~/.hub/shell/go.bash` | `~/.bashrc` |
| zsh | `. ~/.hub/shell/go.zsh` | `~/.zshrc` |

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

## L'arborescence à côté du terminal, avec Ctrl+T

Ctrl+T ouvre un volet qui montre les dossiers en arborescence et ce que git y voit modifié. Encore Ctrl+T le ferme.
Il ne demande aucun autre programme ; sans git, les marques manquent.

```
▾ site •
  ▸ docs
  ▾ src ◂ •
      app.py M
      notes.txt ?
    zeta.txt
2 modifiés
```

Une ligne dans le profil, après celle de Ctrl+G (`hub init` écrit ces fichiers) :

| Shell | Ligne à ajouter | Fichier |
| --- | --- | --- |
| PowerShell 5.1 et 7 | `. "$HOME/.hub/shell/tree.ps1"` | `$PROFILE` |
| bash (Git Bash, WSL, Linux) | `. ~/.hub/shell/tree.bash` | `~/.bashrc` |
| zsh | `. ~/.hub/shell/tree.zsh` | `~/.zshrc` |

| Dans le volet | Effet |
| --- | --- |
| ↑ ↓, Page, Début, Fin | Déplacent |
| → | Ouvre un dossier, puis y entre |
| ← | Ferme un dossier, puis remonte ; tout en haut, montre le dossier au-dessus |
| Entrée | Écrit sur la ligne du terminal : le `cd` d'un dossier, ou le chemin d'un fichier. Rien n'est lancé |
| `m` | Ne montre que ce qui est modifié, et de nouveau tout |
| `q`, Échap, Ctrl+T | Ferme le volet |

- **Les marques.** `M` modifié, `A` ajouté, `D` supprimé, `?` nouveau pour git, `!` en conflit. `•` : un changement se
  trouve plus bas. `◂` : le dossier où est ton shell. Elles se mettent à jour toutes les deux secondes environ, moins
  souvent dans un gros dépôt. Un dépôt rangé dans un dossier ordinaire montre les siennes une fois ouvert.
- **Le volet suit ton shell.** Après un `cd`, il montre le nouveau dossier ; dans un dépôt git, l'arbre part de sa
  racine.
- **Entrée, puis la ligne.** Dans PowerShell sous Windows, le texte arrive seul quand la ligne est vide. Si tu as
  commencé à taper, le hub n'y touche pas : Ctrl+T dans le terminal y ajoute alors le chemin. Dans bash et zsh, c'est
  toujours Ctrl+T qui l'écrit.
- **Où il s'ouvre.** Dans Windows Terminal, Wave Terminal et tmux, c'est un volet du terminal. Dans une autre fenêtre de
  Windows, c'est une petite fenêtre posée à côté de la tienne. Ailleurs, `hub tree --here` dans un second terminal
  montre l'arborescence sans lien avec le premier : Entrée copie alors dans le presse-papiers.
- **Il se ferme avec le shell** qui l'a ouvert.

**Je veux une autre touche.** Ajoute une ligne après celle du hub, ici pour Ctrl+B :
`Set-PSReadLineKeyHandler -Chord 'Ctrl+b' -ScriptBlock { Invoke-HubTree }` dans PowerShell,
`bind -x '"\C-b": __hub_tree'` dans bash, `bindkey '^B' __hub_tree` dans zsh. Si tu te sers des touches de fzf, il
prend lui aussi Ctrl+T : la dernière ligne du profil l'emporte.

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
