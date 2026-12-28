"""hub sync: keep the personal store in a private git repo."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import tempfile

from ..messages import t
from ..secrets import looks_secret
from ..store import Recipe, StoreError, hub_home, load, load_file, store_dir

# Named one by one, so that a file the hub starts keeping later (usage, values typed) never leaves by accident.
KEPT = ("recipes", "marks.yaml", ".gitignore")
_IGNORE = """# Written by hub sync: only the recipes and the marks leave this machine.
/*
!/.gitignore
!/marks.yaml
!/recipes/
*.bak*
*.draft
"""


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    if shutil.which("git") is None:
        raise StoreError(t("git is not installed"))
    done = subprocess.run(["git", "-C", str(hub_home()), *args], stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    if check and done.returncode:
        raise StoreError(t("git {command}: {answer}", command=args[0], answer=(done.stderr or done.stdout).strip()))
    return done


def _out(*args: str) -> str:
    done = git(*args, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def public_address(remote: str) -> str | None:
    """The https address where anyone could read this remote, or None for a remote that has none (a folder, a drive)."""
    found = re.match(r"^(?:ssh://)?(?:[^@/\s]+@)([^:/\s]+)(?::\d+/|[:/])(.+)$", remote)
    if found:
        return f"https://{found.group(1)}/{found.group(2)}"
    found = re.match(r"^https?://(?:[^@/\s]+@)?(.+)$", remote)
    return f"https://{found.group(1)}" if found else None


def is_public(remote: str) -> bool:
    """True when the repo can be read without signing in. False also when it cannot be reached."""
    address = public_address(remote)
    if address is None:
        return False
    with tempfile.TemporaryDirectory() as empty:  # no saved password, no key, no setting of the person
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k.startswith("GIT_SSL")}
        env.update(HOME=empty, USERPROFILE=empty, XDG_CONFIG_HOME=empty, GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
        try:
            return subprocess.run(["git", "-c", "credential.helper=", "ls-remote", address], cwd=empty, env=env,
                                  stdin=subprocess.DEVNULL, capture_output=True, timeout=20).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False


def _recipe_leaks(recipe: Recipe) -> bool:
    """A secret can be cut in two by YAML, or be the default of a parameter named token: look at the values too."""
    texts = [recipe.intent, recipe.notes, *recipe.variants.values()]
    for name, spec in recipe.params.items():
        texts += [str(spec.get("choices_from") or ""), str(spec.get("help") or "")]  # words, not a value of the parameter
        for value in (spec.get("default"), *recipe.fixed_choices(name)):
            texts += [str(value or ""), f"{name}={value or ''}"]
    return any(looks_secret(text) for text in texts)


def leaks_in_files() -> list[str]:
    """Where the files to send look like they hold a secret. Never the text itself."""
    found = []
    for r in load(store_dir()):
        if _recipe_leaks(r):
            found.append(t("{path}: recipe {id}", path=r.source.relative_to(hub_home()).as_posix(), id=r.id))
    listed = _out("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *KEPT)
    for name in filter(None, listed.split("\0")):
        path = hub_home() / name
        if path.is_file():
            for number, line in enumerate(path.read_bytes().decode("utf-8", "replace").splitlines(), 1):
                if looks_secret(line):
                    found.append(t("{name}: line {number}", name=name, number=number))
    return found


def leaks_in_commits(outgoing: str) -> list[str]:
    """The commits about to leave that add a line like a secret, even one a later commit takes out."""
    found, commit, name = [], "", ""
    log = git("log", "-p", "--no-color", "--no-ext-diff", "--no-textconv", "--format=%x00%h", outgoing).stdout
    for line in log.splitlines():
        if line.startswith("\0"):
            commit = line[1:]
        elif line.startswith("+++ "):
            name = line[4:].removeprefix("b/")
        elif line.startswith("+") and looks_secret(line[1:]):
            where = t("commit {commit}: {name}", commit=commit, name=name)
            if where not in found:
                found.append(where)
    return found


def _refuse(found: list[str], advice: str) -> None:
    raise StoreError(t("nothing sent, this looks like a secret:") + "\n  " + "\n  ".join(found) + f"\n{advice}\n"
                     + t("If it is not one: hub sync --not-secret"))


def _branch() -> str:
    return _out("symbolic-ref", "--short", "HEAD") or "main"


def _is_repo() -> bool:
    return (hub_home() / ".git").exists()


def _commit() -> bool:
    # git refuses a name that matches no file, such as a store still empty
    present = [name for name in KEPT
               if _out("ls-files", "--cached", "--others", "--exclude-standard", "--", name)]
    git("add", "-A", "--", *present)
    if git("diff", "--cached", "--quiet", "--", *present, check=False).returncode == 0:
        return False
    git("commit", "-q", "-m", "hub sync", "--", *present)
    return True


def _set_up(remote: str | None) -> None:
    store_dir().mkdir(parents=True, exist_ok=True)
    if not _is_repo():
        git("init", "-q")
        git("symbolic-ref", "HEAD", "refs/heads/main")
        print(t("{folder}: now a git repo", folder=hub_home()))
    ignore = hub_home() / ".gitignore"
    if not ignore.exists():
        ignore.write_text(_IGNORE, encoding="utf-8", newline="\n")
    if remote:
        if remote.startswith("-"):
            raise StoreError(t("not an address: {remote}", remote=remote))
        git("remote", *(("set-url",) if _out("remote", "get-url", "origin") else ("add",)), "origin", remote)
        head = re.search(r"^ref: refs/heads/(\S+)\s+HEAD$", _out("ls-remote", "--symref", "origin", "HEAD"), re.M)
        if head and not _out("rev-parse", "--verify", "-q", "HEAD"):
            git("symbolic-ref", "HEAD", f"refs/heads/{head.group(1)}")  # a second machine follows the first


def _bring(branch: str) -> None:
    """Put this machine's commits after those of the remote; on a conflict, leave everything as it was."""
    if not _out("rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}"):
        return
    done = git("rebase", "-q", "--autostash", f"origin/{branch}", check=False)
    if done.returncode:
        files = _out("diff", "--name-only", "--diff-filter=U").splitlines()
        git("rebase", "--abort", check=False)
        raise StoreError(t(
            "this machine and the remote both changed {files}: nothing was changed here. "
            "Settle it with: git -C \"{home}\" pull --rebase",
            files=", ".join(files) or t("the store"), home=hub_home()))


def _status() -> None:
    remote = _out("remote", "get-url", "origin")
    print(t("repo      {folder} ({branch})", folder=hub_home(), branch=_branch()))
    print(t("remote    {address}", address=public_address(remote) or remote
            or t("none: hub sync init --remote <address>")))
    changed = _out("status", "--porcelain", "--", *[n for n in KEPT if (hub_home() / n).exists()]).splitlines()
    print(t("changed   {count} files not committed", count=len(changed)))
    base = f"refs/remotes/origin/{_branch()}"
    if _out("rev-parse", "--verify", "-q", base):
        ahead, behind = (_out("rev-list", "--left-right", "--count", f"HEAD...{base}") or "0 0").split()
        print(t("to send   {ahead} commits; to take {behind}, as of the last sync", ahead=ahead, behind=behind))


def cmd_sync(args: argparse.Namespace) -> int:
    if args.action == "init":
        _set_up(args.remote)
    elif args.remote:
        raise StoreError(t("--remote goes with init: hub sync init --remote <address>"))
    if not _is_repo():
        raise StoreError(t("{folder} is not a git repo yet: run `hub sync init --remote <address>`", folder=hub_home()))
    if args.action == "status":
        _status()
        return 0
    if (hub_home() / ".git" / "rebase-merge").exists() or (hub_home() / ".git" / "MERGE_HEAD").exists():
        raise StoreError(t("a merge is under way in {folder}: finish it with git first", folder=hub_home()))
    if not args.not_secret:
        found = leaks_in_files()
        if found:
            _refuse(found, t("Replace it with a {{parameter}} (hub edit), then sync again."))
    print(t("committed") if _commit() else t("nothing new to commit"))
    remote = _out("remote", "get-url", "origin")
    if not remote:
        print(t("no remote: kept on this machine only (hub sync init --remote <address>)"))
        return 0
    if not args.public and is_public(remote):
        raise StoreError(t("nothing sent: anyone can read this remote without signing in. Make it private, or pass "
                           "--public if you want your recipes read by all"))
    branch = _branch()
    git("fetch", "-q", "origin")
    _bring(branch)
    base = f"refs/remotes/origin/{branch}"
    known = bool(_out("rev-parse", "--verify", "-q", base))
    outgoing = f"{base}..HEAD" if known else "HEAD"
    count = int(_out("rev-list", "--count", outgoing) or 0)
    if count and not args.not_secret:
        found = leaks_in_commits(outgoing)
        if found:
            _refuse(found, t("It is in the history, even if the file no longer has it. These commits have not left this "
                             "machine:\nto make one clean commit of them, git -C \"{home}\" {command}, then sync again.",
                             home=hub_home(),
                             command=f"reset --soft origin/{branch}" if known else "update-ref -d HEAD"))
    if count:
        git("push", "-q", "-u", "origin", f"HEAD:refs/heads/{branch}")
    # what came from the other machines must still be a store the hub can read
    recipes = [r for path in sorted(store_dir().rglob("*.yaml")) for r in load_file(path)]
    print(t("{count} commits sent; {recipes} recipes of yours", count=count, recipes=len(recipes)))
    return 0


def register(sub) -> None:
    p = sub.add_parser("sync", help="keep your recipes in a private git repo: commit, take, check for secrets, send")
    p.add_argument("action", nargs="?", choices=["init", "status"],
                   help="init: make the repo (with --remote, tie it to a remote); status: where it stands")
    p.add_argument("--remote", metavar="ADDRESS", help="with init: the address of an empty private repo, or of yours")
    p.add_argument("--not-secret", action="store_true", help="send although something looks like a secret")
    p.add_argument("--public", action="store_true", help="send although anyone can read the remote")
    p.set_defaults(run=cmd_sync)
