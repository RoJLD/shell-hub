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

**Une correction annoncée n'est pas là.** Compare `hub --version` avec le [journal](../CHANGELOG.md), réinstalle
avec `--force-reinstall --no-deps` ([commande complète](../README.md#installer)), puis lance `hub init --refresh`
pour les recettes de départ.

## Ctrl+G

**Rien ne se passe.** Vérifie que le raccourci est chargé :

| Shell | Commande | Réponse attendue |
| --- | --- | --- |
| PowerShell | `Get-PSReadLineKeyHandler -Bound \| Where-Object Key -eq 'Ctrl+g'` | Une ligne `HubPick` |
| bash | `bind -X` | Une ligne avec `__hub_pick` |
| zsh | `bindkey '^G'` | `"^G" __hub_pick` |

Sans cette réponse, le profil n'est pas lu ou le raccourci a été remplacé : voir [Profils](#profils). Avec cette
réponse, c'est le terminal qui garde la touche.

**VS Code ouvre une liste de dossiers.** Son terminal utilise Ctrl+G pour les
[dossiers récents](https://code.visualstudio.com/docs/terminal/shell-integration). Ctrl+Alt+G envoie Ctrl+G au
shell.

**Je veux une autre touche.** Ajoute une ligne après celle du hub, ici pour Ctrl+O :

| Shell | Ligne |
| --- | --- |
| PowerShell | `Set-PSReadLineKeyHandler -Chord 'Ctrl+o' -ScriptBlock { Invoke-HubPick }` |
| bash | `bind -x '"\C-o": __hub_pick'` |
| zsh | `bindkey '^O' __hub_pick` |

**Dans bash, Entrée ne valide pas et ce que je tape ne s'affiche pas.** C'est un défaut connu, vu dans bash 5.2
sous Linux : bash laisse le terminal dans un mode où Entrée n'est pas une fin de ligne. En attendant sa
correction, valide avec Ctrl+J.

**Dans bash sur macOS, la commande n'arrive pas sur la ligne.** Le bash fourni par Apple est la version 3.2, et ce
raccourci demande bash 4.0 ou plus récent. Utilise zsh ou installe un bash récent.

**PowerShell ISE.** Le raccourci passe par PSReadLine, qu'ISE n'utilise pas. Prends Windows Terminal ou la console.

**La liste numérotée s'affiche alors que `fzf` est installé.** `hub doctor` dit si `fzf` est trouvé. S'il ne l'est
pas, il manque au `PATH` de ce shell. La variable `HUB_NO_FZF` force aussi la liste numérotée.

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

**Une trace Python finit par `UnicodeDecodeError`.** Un fichier de recettes n'est pas en UTF-8. Dans Windows
PowerShell 5.1, `>` et `Out-File` écrivent en UTF-16, et `Set-Content` dans la page de code de Windows
([détail](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_character_encoding)).
Ouvre le dernier fichier modifié et enregistre-le en UTF-8, avec ou sans BOM.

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

Ouvre un nouveau terminal ensuite. Pour mettre à jour : la dernière ligne, avec `--force`.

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

**Ctrl+G ne fait rien.** Il n'y a pas encore de raccourci pour cmd. Sers-toi de `hub find` et de
`hub show <id> --shell cmd`.

## Recettes

**Une recette existe mais Ctrl+G ne la propose pas.** Elle n'a pas d'écriture pour ce shell : `hub missing` la
liste, et `hub find --all` la trouve.

**Le hub refuse tout à cause d'un fichier.** Le message nomme le fichier et la ligne. C'est souvent une écriture
qui contient `: ` ou commence par `{` : voir [les pièges de YAML](ecrire-une-recette.md#les-pièges-de-yaml).

**J'ai perdu mes changements dans un fichier de départ.** `hub init --refresh` garde l'ancienne version à côté, en
`.bak`. Copie tes recettes dans `local.yaml`, avec un `id` à elles.
