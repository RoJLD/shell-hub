# Dépannage

Commence par `hub doctor`, dans le shell où le problème se produit. Il ne change rien et dit quel shell le hub
croit utiliser, où sont les recettes, si `fzf` est présent et si le terminal s'ouvre.

- [La commande `hub`](#la-commande-hub)
- [Ctrl+G](#ctrlg)
- [Profils](#profils)
- [Encodage](#encodage)
- [WSL](#wsl)
- [cmd](#cmd)
- [Recettes](#recettes)

## La commande `hub`

**`hub` est introuvable.** Le dossier des scripts de Python n'est pas dans le `PATH`. `python -m pip show -f
shell-hub` montre où `hub` a été posé, par rapport à la ligne `Location`. Ajoute ce dossier au `PATH`, puis
ouvre un nouveau terminal.

**`hub --version` ne répond pas `hub` suivi d'un numéro.** Un autre programme porte ce nom, par exemple l'ancien
outil `hub` de GitHub. Pour voir lequel passe en premier : `Get-Command hub -All` dans PowerShell, `type -a hub`
dans bash et zsh, `where hub` dans cmd.

**Une correction annoncée n'est pas là.** Compare `hub --version` avec le [journal](../CHANGELOG.md), puis lance
`hub update`. Avant la 0.4.0, cette commande n'existe pas : voir [Installer](../README.md#installer). Les recettes de départ suivent le
paquet ; si tu viens de la version 0.3 ou d'avant, lance `hub init` une fois pour retirer leurs anciennes copies.

**`hub update` n'a rien changé sous Windows.** La mise à jour se fait dans une nouvelle fenêtre, une fois `hub`
terminé. Si aucune ne s'est ouverte, colle la ligne que `hub update` a affichée. Pour une copie installée par scoop :
`scoop update shell-hub`.

## Ctrl+G

**Rien ne se passe.** `hub doctor` dit quel profil charge le raccourci. Vérifie ensuite que le shell le connaît :

| Shell | Commande | Réponse attendue |
| --- | --- | --- |
| PowerShell | `Get-PSReadLineKeyHandler -Bound \| Where-Object Key -eq 'Ctrl+g'` | Une ligne `HubPick` |
| bash | `bind -X` | Une ligne avec `__hub_pick` |
| zsh | `bindkey '^G'` | `"^G" __hub_pick` |

Sans cette réponse, le profil n'est pas lu ou le raccourci a été remplacé : voir [Profils](#profils). Avec cette
réponse, c'est le terminal qui garde la touche.

**Le terminal est lent à s'ouvrir.** `hub doctor` le dit quand le profil lance encore le hub à chaque ouverture, avec
`hub shell-init`. Lance `hub init`, puis remplace cette ligne par celle qu'il montre, qui lit un fichier.

**Le terminal dit que `hub.ps1`, `hub.bash`, `hub.zsh` ou `hub.fish` est introuvable.** Lance `hub init`, qui écrit ces
fichiers dans `~/.hub/shell`.

**VS Code ouvre une liste de dossiers.** Son terminal utilise Ctrl+G pour les
[dossiers récents](https://code.visualstudio.com/docs/terminal/shell-integration). Ctrl+Alt+G envoie Ctrl+G au
shell. Pour échanger les deux, `hub keys vscode` imprime le raccourci à coller : Ctrl+Maj+P, puis
« Preferences: Open Keyboard Shortcuts (JSON) ». Ctrl+G reste « aller à la ligne » dans l'éditeur. Ctrl+O n'a besoin de
rien : VS Code le laisse au shell.

**Je veux une autre touche.** Ajoute une ligne après celle du hub, ici pour Ctrl+T :

| Shell | Ligne |
| --- | --- |
| PowerShell | `Set-PSReadLineKeyHandler -Chord 'Ctrl+t' -ScriptBlock { Invoke-HubPick }` |
| bash | `bind -x '"\C-t": __hub_pick'` |
| zsh | `bindkey '^T' __hub_pick` |

**Dans bash, Entrée ne valide pas et ce que je tape ne s'affiche pas.** C'est un défaut de la version 0.4.0 et des
précédentes : mets `hub` à jour, puis ouvre un nouveau terminal. En attendant, valide avec Ctrl+J.

**Dans bash sur macOS, le hub dit que Ctrl+G demande bash 4.** Le bash fourni par Apple est la version 3.2, qui ne
peut pas poser ce raccourci. Utilise zsh, le shell par défaut de macOS, ou installe un bash récent.

**Dans la fenêtre de Git Bash, Ctrl+G ne montre rien et ne rend pas la main.** C'est un défaut de la version 0.6.0 et
des précédentes : quitte avec Ctrl+C, puis mets `hub` à jour.

**PowerShell ISE.** Le raccourci passe par PSReadLine, qu'ISE n'utilise pas. Prends Windows Terminal ou la console.

**Le choix n'a pas l'aspect attendu.** Le hub prend `fzf` s'il le trouve, sinon son propre sélecteur, et une liste
numérotée quand ce sélecteur ne peut pas s'ouvrir. C'est toujours le cas dans Git Bash sans `fzf`. Si `fzf` est
installé mais pas utilisé, `hub doctor` dit s'il est trouvé : sinon, il manque au `PATH` de ce shell. Pour imposer un
choix, mets `HUB_PICKER` à `fzf`, `builtin` ou `list`.

**`rien ne correspond` (`nothing matches`).** Aucune recette de ce shell ne correspond à ce qui est tapé sur la ligne. Si l'une d'elles
convient mais que son programme n'est pas installé, le message le nomme.

## Profils

**PowerShell : quel fichier ?** Windows PowerShell 5.1 et PowerShell 7 ont chacun le leur ; la ligne doit être
dans les deux si tu utilises les deux. Tape `$PROFILE` dans chacun pour voir son chemin. Pour créer le fichier
sans écraser celui qui existe, puis l'ouvrir :

```powershell
if (!(Test-Path $PROFILE)) { New-Item -ItemType File -Path $PROFILE -Force }
notepad $PROFILE
```

**« L'exécution de scripts est désactivée sur ce système ».** La
[stratégie d'exécution](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_execution_policies)
empêche de lire le profil. Pour ton compte seulement, celle-ci autorise les scripts locaux :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Sur une machine gérée par une entreprise, ce réglage peut être imposé : demande avant de le changer.

**Git Bash et bash sur macOS.** Un shell de connexion lit `~/.bash_profile` et pas `~/.bashrc`. Si le raccourci
manque, ajoute à `~/.bash_profile` : `[ -f ~/.bashrc ] && . ~/.bashrc`.

**L'ordre des lignes.** La ligne du hub va à la fin du fichier, après :

- `set -o vi` dans bash et `bindkey -v` dans zsh, qui changent de jeu de touches ;
- `Set-PSReadLineOption -EditMode` dans PowerShell, qui remet les raccourcis à zéro ;
- les greffons qui posent leurs propres raccourcis.

Ouvre ensuite un nouveau terminal.

## Encodage

**`ce fichier n'est pas en UTF-8` (`not a UTF-8 file: save it again as UTF-8`).** Le fichier de recettes nommé dans le message n'est pas en UTF-8. Dans Windows
PowerShell 5.1, `>` et `Out-File` écrivent en UTF-16, et `Set-Content` dans la page de code de Windows
([détail](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_character_encoding)).
Ouvre-le dans un éditeur et enregistre-le en UTF-8, avec ou sans BOM. Pour un export, `hub export -o fichier.yaml`
évite le problème.

**Les accents sont faux quand PowerShell capture la sortie.** `hub` écrit en UTF-8, mais `$x = hub show …` ou
`hub find … | …` décode avec la page de code de la console. Avant la commande, ou dans le profil :

```powershell
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
```

Ctrl+G fait ce réglage tout seul, le temps du choix.

## WSL

**`hub` n'existe pas dans WSL.** Windows et chaque distribution ont leur propre Python : installe `hub` aussi dans
la distribution.

**`error: externally-managed-environment`.** Debian et Ubuntu protègent le Python du système. `pipx` installe
`hub` à part :

```
sudo apt install pipx
pipx ensurepath
pipx install git+https://github.com/RoJLD/shell-hub
```

Ouvre un nouveau terminal ensuite. Pour mettre à jour : `hub update`.

**Les recettes de Windows n'apparaissent pas.** WSL a son propre dossier `~/.hub`. Pour partager celui de Windows,
mets cette ligne dans le `~/.bashrc` de WSL, avant celle du hub, avec ton nom d'utilisateur Windows :

```
export HUB_HOME=/mnt/c/Users/<nom>/.hub
```

Le journal d'usage devient commun lui aussi.

## cmd

**`hub` montre des commandes PowerShell.** Sous Windows, le hub ne distingue pas cmd de PowerShell et suppose
PowerShell. Dans cmd, ajoute `--shell cmd`, ou `set HUB_SHELL=cmd` pour toute la session. Ne rends pas ce réglage
permanent avec `setx` : il vaudrait aussi pour PowerShell et Git Bash.

**Ctrl+G ne fait rien.** cmd seul n'a pas de raccourcis : il faut Clink, voir le
[README](../README.md#le-raccourci-ctrlg). Sans lui, sers-toi de `hub find` et de
`hub show <id> --shell cmd`.

## Recettes

**Une recette existe mais elle n'est pas proposée.** `hub find --all` la trouve si elle n'a pas d'écriture pour ce
shell ou si son programme n'est pas installé. Si `hub find --all` ne la trouve pas non plus, tu l'as peut-être
cachée : `hub rm --undo <id>` la remet.

**Une recette de départ corrigée ne change pas chez toi.** Tu en as une version dans ton magasin, et elle passe
devant. `hub rm <id>` supprime la tienne et remet celle du paquet.

**Le hub refuse tout à cause d'un fichier.** Le message nomme le fichier et la ligne. C'est souvent une écriture
qui contient `: ` ou commence par `{` : voir [les pièges de YAML](ecrire-une-recette.md#les-pièges-de-yaml).

**Des fichiers `.bak` sont apparus dans `~/.hub/recipes`.** `hub init` retire les copies des recettes de départ
faites par une ancienne version et garde le fichier d'origine en `.bak`. Ce que tu avais changé ou vérifié reste en
place. Tu peux supprimer les `.bak` une fois que tu as vérifié.
