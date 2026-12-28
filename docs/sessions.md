# Les sessions durables

`hub sessions` garde un shell en vie quand sa fenêtre se ferme : ses variables, son dossier, son écran et la commande
qui y tourne. On le retrouve depuis une autre fenêtre. C'est pour Windows ; sous Linux et macOS, tmux le fait déjà.

| Commande | Effet |
|---|---|
| `hub sessions open` | Ouvre une session au nom du dossier courant, dans le shell où tu es, ou retrouve celle qui existe |
| `hub sessions open build --shell bash` | Avec un nom et un shell choisis : `pwsh`, `powershell`, `bash` (Git Bash) ou `wsl` |
| `hub sessions open notes -- vim notes.md` | Un programme au lieu d'un shell |
| `hub sessions` | La liste : nom, état, âge, shell, dossier |
| `hub sessions detach [nom]` | Ferme la fenêtre d'une session, qui continue |
| `hub sessions rename ancien nouveau` | Change son nom |
| `hub sessions close nom` | L'arrête, avec les programmes qui y tournent |

**F12** quitte la session sans l'arrêter ; fermer la fenêtre ou l'onglet fait la même chose. `exit` l'arrête, comme
d'habitude.

L'état est `ouverte` (une fenêtre la montre), `en attente` (elle tourne sans fenêtre) ou `arrêtée` (un redémarrage l'a
coupée).

## Après un redémarrage de Windows

Un redémarrage ou une fermeture de session Windows arrête tous les programmes, et rien ne peut les ramener. La session
reste dans la liste, `arrêtée`. `hub sessions open <nom>` la relance avec le même shell, dans le dossier où elle
était, et réactive l'environnement virtuel Python qui était actif.

Les autres variables ne reviennent pas : elles contiennent souvent des mots de passe ou des clés, donc le hub ne les
écrit pas sur le disque. Rien n'est à lancer au démarrage de Windows.

Le dossier est suivi dans PowerShell, Git Bash et bash sous WSL. Pour un autre programme, c'est celui du départ.

## Limites

- Une seule fenêtre à la fois : ouvrir une session ailleurs la retire de la fenêtre qui l'avait.
- Dans une fenêtre d'une autre taille, les anciennes lignes restent coupées à l'ancienne largeur,
  et la première ligne tapée peut s'afficher trop haut. Ce qu'elle fait est juste, et la suivante est à sa place.
- Les variables d'environnement sont celles de la première fenêtre.
- La fenêtre propre à Git Bash ne convient pas : ouvre Git Bash dans Windows Terminal.
- Avant une mise à jour du hub installé par winget ou scoop, ferme les sessions : le programme en cours d'usage ne
  peut pas être remplacé. Avec pipx ou pip, ce n'est pas nécessaire.

## Qui peut accéder à une session

Écrire dans une session, c'est lancer des commandes à ta place. Voici ce qui la protège.

- **Un autre utilisateur du PC, ou un autre ordinateur, ne peut pas l'atteindre.** Elle n'ouvre aucun port réseau. Son
  canal (un « named pipe ») n'accepte que ton compte et le système, et refuse les connexions distantes.
- **Chaque côté prouve à l'autre qu'il connaît une clé** tirée au hasard pour cette session, sans l'envoyer. Un
  programme qui se ferait passer pour une session disparue ne reçoit donc pas ce que tu tapes.
- **La clé est dans `%LOCALAPPDATA%\shell-hub\sessions`**, un dossier que seuls ton compte, les administrateurs et le
  système peuvent lire, et que `hub sync` ne publie pas.
- **Une session ouverte en administrateur** ne se laisse rejoindre que depuis une fenêtre administrateur.
- **Un fichier affiché dans la session** ne peut pas choisir le dossier ni l'environnement où elle sera relancée :
  l'annonce du shell porte une marque que lui seul connaît.

**Ce qui n'est pas protégé :** un programme lancé par toi, avec tes droits, peut lire la clé et écrire dans tes
sessions ordinaires. Il pouvait déjà tout faire à ta place, par exemple changer ton profil PowerShell.
