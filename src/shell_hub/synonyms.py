"""Words that mean the same in a search, in French and in English, accents already removed.

A search word also matches a recipe through any word of its group, for a little less than the word itself.
The groups are about what one does in a shell; they are not a dictionary.
"""

from __future__ import annotations

GROUPS = [
    {"delete", "remove", "erase", "supprimer", "effacer", "enlever", "rm", "del"},
    {"list", "show", "display", "lister", "afficher", "voir", "montrer", "ls", "dir"},
    {"find", "search", "locate", "chercher", "trouver", "rechercher", "grep"},
    {"file", "files", "fichier", "fichiers"},
    {"folder", "folders", "directory", "directories", "dossier", "dossiers", "repertoire", "repertoires"},
    {"kill", "stop", "terminate", "tuer", "arreter", "stopper"},
    {"process", "processes", "processus", "task", "tache"},
    {"size", "taille", "weight", "poids"},
    {"copy", "copier", "cp", "duplicate", "dupliquer"},
    {"move", "rename", "deplacer", "renommer", "mv"},
    {"download", "fetch", "telecharger", "recuperer"},
    {"branch", "branches", "branche"},
    {"container", "containers", "conteneur", "conteneurs"},
    {"log", "logs", "journal", "journaux"},
    {"env", "environment", "environnement", "variable", "variables"},
    {"network", "reseau", "net"},
    {"disk", "disque", "drive", "lecteur"},
    {"archive", "zip", "compress", "compresser", "tar"},
    {"extract", "unzip", "extraire", "decompresser"},
    {"count", "compter", "number", "nombre"},
    {"listen", "listening", "ecouter", "ecoute"},
    {"hash", "checksum", "empreinte", "sha256"},
    {"follow", "watch", "suivre", "tail"},
    {"open", "ouvrir"},
    {"create", "new", "make", "creer", "nouveau", "nouvelle"},
    {"undo", "revert", "cancel", "annuler", "defaire"},
    {"hidden", "cache", "caches"},
    {"big", "biggest", "large", "largest", "gros", "grand", "volumineux"},
    {"free", "libre", "available", "disponible"},
    {"history", "historique"},
    {"change", "modify", "edit", "changer", "modifier", "editer"},
    {"compare", "diff", "comparer", "difference"},
    {"current", "courant", "courante", "actuel", "actuelle"},
    {"install", "installer"},
    {"update", "upgrade", "mettre", "maj"},
    {"run", "start", "launch", "lancer", "demarrer", "executer"},
    {"restart", "reload", "redemarrer", "recharger", "relancer"},
    {"address", "adresse", "ip"},
    {"name", "nom"},
    {"user", "utilisateur", "account", "compte"},
    {"password", "passwd", "motdepasse"},
    {"last", "latest", "recent", "dernier", "derniere", "derniers"},
    {"line", "lines", "ligne", "lignes"},
    {"text", "texte", "string", "chaine"},
    {"commit", "commits", "valider"},
    {"merge", "fusionner", "fusion"},
    {"clean", "cleanup", "nettoyer", "purger", "prune"},
    {"shell", "terminal", "console"},
]

_BY_WORD: dict[str, set[str]] = {}
for _group in GROUPS:
    for _word in _group:
        _BY_WORD.setdefault(_word, set()).update(_group)


def of(word: str) -> set[str]:
    """The other words of this word's groups; empty when it has none."""
    return _BY_WORD.get(word, set()) - {word}
