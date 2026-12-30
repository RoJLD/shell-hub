# Les sessions durables

`hub sessions` garde un shell en vie quand sa fenêtre se ferme : ses variables, son dossier, son écran et la commande
qui y tourne. On le retrouve depuis une autre fenêtre. C'est pour Windows ; sous Linux et macOS, tmux le fait déjà.
Les sessions [sur un serveur](#sur-un-serveur-par-ssh) s'ouvrent depuis les trois systèmes.

| Commande | Effet |
|---|---|
| `hub sessions open` | Ouvre une session au nom du dossier courant, dans le shell où tu es, ou retrouve celle qui existe |
| `hub sessions open build --shell bash` | Avec un nom et un shell choisis : `pwsh`, `powershell`, `bash` (Git Bash) ou `wsl` |
| `hub sessions open notes -- vim notes.md` | Un programme au lieu d'un shell |
| `hub sessions open build --ssh moi@serveur` | Sur un serveur, dans son tmux ou son Zellij |
| `hub sessions` | La liste : nom, état, âge, shell, dossier, item du Brain |
| `hub sessions detach [nom]` | Ferme la fenêtre d'une session, qui continue |
| `hub sessions lot [nom]` | L'[item du Brain](#litem-du-brain-dune-session) auquel sert une session, et ce qui t'attend dessus |
| `hub sessions rename ancien nouveau` | Change son nom |
| `hub sessions close nom` | L'arrête, avec les programmes qui y tournent |

**F12** quitte la session sans l'arrêter ; fermer la fenêtre ou l'onglet fait la même chose. `exit` l'arrête, comme
d'habitude.

L'état est `ouverte` (une fenêtre la montre), `en attente` (elle tourne sans fenêtre) ou `arrêtée` (un redémarrage l'a
coupée, ou la connexion à son serveur est perdue).

## Après un redémarrage de Windows

Un redémarrage ou une fermeture de session Windows arrête tous les programmes, et rien ne peut les ramener. La session
reste dans la liste, `arrêtée`. `hub sessions open <nom>` la relance avec le même shell, dans le dossier où elle
était, et réactive l'environnement virtuel Python qui était actif.

Les autres variables ne reviennent pas : elles contiennent souvent des mots de passe ou des clés, donc le hub ne les
écrit pas sur le disque. Rien n'est à lancer au démarrage de Windows.

Le dossier est suivi dans PowerShell, Git Bash et bash sous WSL. Pour un autre programme, c'est celui du départ.

## Sur un serveur, par ssh

`hub sessions open build --ssh moi@serveur` se connecte avec `ssh` et rejoint la session `build` du serveur, ou la crée.
Sans nom, la session prend celui du serveur. Ce qui suit `--ssh` est ce que tu donnerais à `ssh` : un nom de
`~/.ssh/config`, `moi@serveur` ou `ssh://moi@serveur:2222`. Les clés, l'agent et les mots de passe marchent comme avec
`ssh`, et le hub n'en garde rien.

Rien n'est à installer du hub sur le serveur. La session y est tenue par ce qu'il a déjà :

1. une session de ce nom, dans tmux ou dans Zellij, est rejointe ;
2. sinon elle est créée dans tmux, ou dans Zellij s'il n'y a pas tmux ;
3. sans l'un ni l'autre, tu as un shell ordinaire, et une ligne le dit : ce qui y tourne s'arrête si la connexion est
   coupée.

`hub sessions list --ssh moi@serveur` montre les sessions tmux et Zellij du serveur, y compris celles ouvertes sans le
hub. Zellij ne dit pas si une fenêtre montre une session : son état est alors `-`.

**Sous Windows**, la session est aussi dans `hub sessions`, avec son serveur à la place du dossier. F12 la quitte et la
connexion reste ouverte. Si elle est coupée (réseau, veille du PC), la session passe à `arrêtée` au bout de deux
minutes au plus, et `hub sessions open build` s'y reconnecte. `hub sessions close build` ne ferme que la connexion : sur
le serveur, la session continue, et c'est `exit` dans son shell qui l'arrête. `hub output` ne garde rien de ce qui
tourne sur un serveur.

Rejoindre tmux prend une à deux secondes de plus sous Windows. Le `ssh` de Windows fait parfois répondre deux fois le terminal à
tmux, et la seconde réponse (`61;6;7;21...`) serait tapée dans ton shell. La fenêtre passe donc d'abord par une session
tmux d'attente, `hub-opening-...`, qui disparaît aussitôt.

**Sous Linux et macOS**, la fenêtre devient celle de `ssh`. Pour la quitter sans l'arrêter, ferme-la, ou détache-la avec
les touches de tmux (Ctrl+B puis D) ou de Zellij (Ctrl+O puis D).

## L'item du Brain d'une session

Une session peut dire à quel item du [Brain](https://github.com/RoJLD/brain) elle sert. La liste montre alors l'item et
le nombre de choses qui t'attendent dessus, et `hub sessions lot` en donne le détail :

```
Repeindre la porte  [brain:maison:wi-paint-door]
  doing, choisi pour cette session
ce qui t'attend :
  à décider: La couleur de la porte
    recommandé : bleu
    brain decision answer ddr-2026-12-30-couleur <option>
```

- **Sans rien faire**, c'est l'item encore ouvert que nomme la branche git du dossier, comme pour `hub lot`.
- **Pour le choisir** : `hub sessions open build --lot wi-paint-door`, ou `hub sessions lot build --set wi-paint-door`
  si elle existe déjà. Ce choix passe avant la branche et survit à un redémarrage ; `--clear` l'oublie. Une session ssh
  n'a que ce moyen.

L'item est cherché dans le dépôt du dossier, puis dans les projets du `projects.yaml` de ton Brain personnel. Ce qui
t'attend vient des décisions, gestes et autorisations en attente (`records/ddr`) qui nomment l'item, de sa question
ouverte et de son blocage extérieur. Le hub lit ces fichiers et n'y écrit rien. `brain queue` lit d'autres sources, dont
les refus de permission et les questions posées dans une conversation : elles ne sont pas ici.

La référence `brain:<projet>:<item>` est celle d'App Focus et de `brain focus record` : une session de shell et une
session de focus sur le même item portent le même nom. `HUB_BRAIN=off` arrête cette lecture.

## Pour un autre programme

`hub sessions --json` donne la liste à un tableau de bord ou à un script. `state` vaut `open`, `waiting`, `stopped` ou
`error`, et `problem` dit alors pourquoi ; `host` nomme le serveur d'une session ssh, `agent` le programme qui l'a
ouverte par [`hub mcp`](agents.md#donner-une-session-à-un-agent). `lot` vaut `null`, ou donne l'item du Brain : `ref`,
`project`, `id`, `title`, `status`, `chosen_by` (`chosen` ou `branch`) et `pending`, ce qui t'attend. La clé d'une
session n'y est jamais. Sous Linux et macOS, la liste est vide. Le [cockpit du Brain](agents.md#dans-le-cockpit-du-brain) la lit.

## Limites

- Une seule fenêtre à la fois : ouvrir une session ailleurs la retire de la fenêtre qui l'avait.
- Dans une fenêtre d'une autre taille, les anciennes lignes restent coupées à l'ancienne largeur.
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
