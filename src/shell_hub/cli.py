"""The `hub` command."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from collections import Counter
from importlib import resources
from pathlib import Path

from . import __version__, history, translate, usage
from .search import rank
from .secrets import looks_secret
from .store import FALLBACK, Recipe, StoreError, hub_home, load, load_file, problems, save_file, store_dir


def detect_shell() -> str:
    """The shell to write for when --shell is not given."""
    forced = os.environ.get("HUB_SHELL")
    if forced:
        return forced
    if os.environ.get("MSYSTEM"):  # Git Bash, MSYS2
        return "bash"
    if os.name == "nt":
        return "pwsh"
    name = Path(os.environ.get("SHELL") or "bash").name
    return name if name in FALLBACK else "bash"


def _one_line(command: str) -> str:
    return " ⏎ ".join(command.splitlines())


def _load_checked() -> list[Recipe]:
    recipes = load()
    if not recipes:
        raise StoreError(f"no recipe in {store_dir()}: run `hub init` first")
    return recipes


def _find(recipes: list[Recipe], recipe_id: str) -> Recipe:
    for r in recipes:
        if r.id == recipe_id:
            return r
    raise StoreError(f"no recipe with id {recipe_id}")


def _values(pairs: list[str]) -> dict[str, str]:
    out = {}
    for pair in pairs or []:
        name, sep, value = pair.partition("=")
        if not sep:
            raise StoreError(f"-p expects name=value, got {pair}")
        out[name] = value
    return out


class _Tty:
    """The terminal itself, so that stdout stays free for the chosen command."""

    def __init__(self) -> None:
        self.inp, self.out, self._opened = sys.stdin, sys.stderr, []
        if os.environ.get("HUB_NO_TTY"):
            return
        names = ("CONIN$", "CONOUT$") if os.name == "nt" else ("/dev/tty", "/dev/tty")
        try:
            inp = open(names[0], "r", encoding="utf-8", errors="replace")
            out = open(names[1], "w", encoding="utf-8", errors="replace")
        except OSError:
            return
        self.inp, self.out, self._opened = inp, out, [inp, out]

    def say(self, text: str = "") -> None:
        print(text, file=self.out, flush=True)

    def ask(self, prompt: str) -> str | None:
        print(prompt, end="", file=self.out, flush=True)
        line = self.inp.readline()
        return None if line == "" else line.strip()

    def close(self) -> None:
        for handle in self._opened:
            handle.close()


def _choose_fzf(ranked: list[Recipe], shell: str, query: str) -> Recipe | None:
    lines = [f"{r.id}\t{r.intent}\t{_one_line(r.variant_for(shell)[1])}" for r in ranked]
    try:
        done = subprocess.run(
            ["fzf", "--delimiter", "\t", "--with-nth", "2,3", "--query", query, "--height", "40%",
             "--reverse", "--prompt", "hub> "],
            input="\n".join(lines), stdout=subprocess.PIPE, text=True, encoding="utf-8",
        )
    except OSError:
        return None
    if done.returncode != 0 or not done.stdout.strip():
        return None
    return _find(ranked, done.stdout.split("\t", 1)[0].strip())


def _choose_list(ranked: list[Recipe], shell: str, tty: _Tty, limit: int = 15) -> Recipe | None:
    shown = ranked[:limit]
    tty.say()  # leave the prompt line, where the search is still typed
    for i, r in enumerate(shown, 1):
        tty.say(f"{i:>3}  {r.intent}  [{r.id}]")
        tty.say(f"     {_one_line(r.variant_for(shell)[1])}")
    if len(ranked) > limit:
        tty.say(f"     … {len(ranked) - limit} more: type more words to narrow")
    answer = tty.ask(f"hub> number (1-{len(shown)}), empty to cancel: ")
    if not answer or not answer.isdigit() or not 1 <= int(answer) <= len(shown):
        return None
    return shown[int(answer) - 1]


def cmd_pick(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    # The PowerShell binding passes the line through the environment: Windows PowerShell 5.1 breaks an argument
    # that holds double quotes.
    query = args.query if args.query is not None else os.environ.get("HUB_QUERY", "")
    recipes = [r for r in _load_checked() if r.variant_for(shell)]
    ranked = rank(query, recipes, shell, usage.counts())
    tty = _Tty()
    try:
        if not ranked:
            tty.say(f"hub: nothing matches « {query} » for {shell}")
            return 1
        use_fzf = shutil.which("fzf") and not os.environ.get("HUB_NO_FZF") and not os.environ.get("HUB_NO_TTY")
        if use_fzf:
            # fzf does its own matching: give it every recipe, the best first.
            rest = [r for r in rank("", recipes, shell, usage.counts()) if r not in ranked]
            chosen = _choose_fzf(ranked + rest, shell, query)
        else:
            chosen = _choose_list(ranked, shell, tty)
        if chosen is None:
            return 1
        values = {}
        for name in chosen.params_in(shell):
            spec = chosen.params.get(name) or {}
            default = spec.get("default")
            hint = f" ({spec['help']})" if spec.get("help") else ""
            shown_default = f" [{default}]" if default is not None else ""
            answer = tty.ask(f"{name}{hint}{shown_default}: ")
            if answer is None:
                return 1
            if answer:
                values[name] = answer
            elif default is None:
                tty.say(f"hub: {name} needs a value")
                return 1
        if chosen.danger:
            tty.say("hub: this command deletes or overwrites: read it before you press Enter")
        if shell not in chosen.verified:
            tty.say(f"hub: note: nobody has checked this one in {shell} yet. "
                    f"If it works: hub verify {chosen.id} --shell {shell}")
            if chosen.notes:
                tty.say(f"hub: {chosen.notes}")
        print(chosen.render(shell, values))
        usage.record(chosen.id, shell)
        return 0
    finally:
        tty.close()


def cmd_find(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    recipes = _load_checked() if args.all else [r for r in _load_checked() if r.variant_for(shell)]
    ranked = rank(" ".join(args.words), recipes, None if args.all else shell, usage.counts())
    for r in ranked:
        found = r.variant_for(shell)
        mark = "✓" if shell in r.verified else " "
        print(f"{r.id:<24} {mark} {r.intent}")
        print(f"{'':<27}{_one_line(found[1]) if found else '(no spelling for ' + shell + ')'}")
    return 0 if ranked else 1


def cmd_show(args: argparse.Namespace) -> int:
    recipe = _find(_load_checked(), args.id)
    if args.shell or args.param:
        shell = args.shell or detect_shell()
        print(recipe.render(shell, _values(args.param)))
        return 0
    print(f"{recipe.id}: {recipe.intent}")
    if recipe.tags:
        print(f"tags: {', '.join(recipe.tags)}")
    for name, spec in recipe.params.items():
        print(f"param {name}: default {spec.get('default', '(none)')}" + (f", {spec['help']}" if spec.get("help") else ""))
    for shell, command in recipe.variants.items():
        runs = [s for s, chain in FALLBACK.items() if recipe.variant_for(s) == (shell, command)]
        checked = [s for s in runs if s in recipe.verified]
        state = f"verified in {', '.join(checked)}" if checked else "not verified"
        print(f"\n[{shell}] {state}")
        print(command)
    if recipe.danger:
        print("\ndanger: deletes or overwrites")
    if recipe.notes:
        print(f"\n{recipe.notes}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    variants = {s: getattr(args, s) for s in ("any", "bash", "zsh", "fish", "pwsh", "cmd", "nu") if getattr(args, s)}
    params = {}
    for name, value in _values(args.param).items():
        params[name] = {"default": value} if value else {}
    recipe = Recipe(id=args.id, intent=args.intent, variants=variants, tags=args.tag or [], params=params,
                    danger=args.danger, notes=args.notes or "")
    path = store_dir() / (args.file if args.file.endswith(".yaml") else args.file + ".yaml")
    recipe.source = path
    existing = load()
    if any(looks_secret(v) for v in variants.values()) and not args.force:
        raise StoreError("a variant looks like it holds a secret: replace it with a {{parameter}}, or pass --force")
    found = [p for p in problems(existing + [recipe]) if f": {recipe.id}:" in p and "secret" not in p]
    if found:
        raise StoreError("; ".join(found))
    in_file = load_file(path) if path.is_file() else []
    save_file(path, in_file + [recipe])
    print(f"added {recipe.id} to {path}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    recipe = _find(_load_checked(), args.id)
    if recipe.variant_for(shell) is None:
        raise StoreError(f"{recipe.id} has no spelling for {shell}")
    in_file = load_file(recipe.source)
    for r in in_file:
        if r.id == recipe.id:
            if args.undo:
                r.verified = [s for s in r.verified if s != shell]
            elif shell not in r.verified:
                r.verified.append(shell)
    save_file(recipe.source, in_file)
    print(f"{recipe.id}: {'no longer ' if args.undo else ''}verified in {shell}")
    return 0


def cmd_missing(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    missing = [r for r in _load_checked() if r.variant_for(shell) is None]
    for r in missing:
        print(f"{r.id:<24} {r.intent}  (has: {', '.join(r.variants)})")
    print(f"{len(missing)} recipes have no spelling for {shell}", file=sys.stderr)
    return 0


def cmd_translate(args: argparse.Namespace) -> int:
    target = args.to
    recipe = _find(_load_checked(), args.id)
    if target in recipe.variants and not args.replace:
        raise StoreError(f"{recipe.id} already has a {target} spelling: pass --replace to propose another")
    proposal = translate.propose(recipe, target, args.with_)
    found = translate.check(recipe, target, proposal)
    if found:
        if proposal and proposal.upper() != translate.NONE:
            print(proposal, file=sys.stderr)
        raise StoreError("; ".join(found))
    if args.dry_run:
        print(proposal)
        return 0
    tty = _Tty()
    try:
        tty.say(f"{recipe.id}: {recipe.intent}")
        for shell, command in recipe.variants.items():
            tty.say(f"  [{shell}] {_one_line(command)}")
        tty.say(f"  [{target}] proposed:")
        tty.say(f"      {_one_line(proposal)}")
        answer = tty.ask("hub> record this spelling, not verified? [y/N] ")
    finally:
        tty.close()
    if (answer or "").lower() not in ("y", "yes", "o", "oui"):
        print("nothing recorded")
        return 1
    in_file = load_file(recipe.source)
    for r in in_file:
        if r.id == recipe.id:
            r.variants[target] = proposal
            r.verified = [s for s in r.verified if r.variant_for(s) and r.variant_for(s)[0] != target]
    save_file(recipe.source, in_file)
    print(f"{recipe.id}: {target} spelling recorded; run it, then `hub verify {recipe.id} --shell {target}`")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    """What this machine and this shell give the hub; nothing is changed."""
    shell = args.shell or detect_shell()
    rows = [("hub", __version__), ("python", f"{sys.version.split()[0]} ({sys.platform})"),
            ("shell", f"{shell}" + ("" if args.shell or os.environ.get("HUB_SHELL") else " (detected)")),
            ("MSYSTEM", os.environ.get("MSYSTEM") or "-"),
            ("WSL", os.environ.get("WSL_DISTRO_NAME") or "-")]
    try:
        recipes = load()
        runnable = sum(1 for r in recipes if r.variant_for(shell))
        verified = sum(1 for r in recipes if shell in r.verified)
        rows.append(("store", f"{store_dir()}: {len(recipes)} recipes, {runnable} for {shell}, {verified} verified"))
        found = problems(recipes)
        rows.append(("store check", "ok" if not found else f"{len(found)} problems: run `hub check`"))
    except StoreError as exc:
        rows.append(("store", f"unreadable: {exc}"))
    rows.append(("fzf", shutil.which("fzf") or "not found: the numbered list is used"))
    tty = _Tty()
    rows.append(("terminal", "opened directly" if tty._opened else "not opened: stdin and stderr are used"))
    tty.close()
    rows.append(("stdin is a terminal", str(sys.stdin.isatty())))
    try:
        rows.append(("translator", translate.default_translator()))
    except StoreError:
        rows.append(("translator", "none: set HUB_TRANSLATOR"))
    rows.append(("picks recorded", str(len(usage.entries()))))
    for name, value in rows:
        print(f"{name:<20} {value}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    recipes = load()
    found = problems(recipes)
    for line in found:
        print(line)
    shells = Counter(s for r in recipes for s in FALLBACK if r.variant_for(s))
    verified = Counter(s for r in recipes for s in r.verified)
    print(f"{len(recipes)} recipes in {store_dir()}, {len(found)} problems")
    for shell in ("bash", "pwsh", "cmd"):
        print(f"  {shell}: {shells[shell]} runnable, {verified[shell]} verified")
    return 1 if found else 0


def _free_backup(path: Path) -> Path:
    """The first free name beside a file: git.yaml.bak, then git.yaml.bak2, and so on."""
    number = 1
    while True:
        backup = path.with_name(f"{path.name}.bak{number if number > 1 else ''}")
        if not backup.exists():
            return backup
        number += 1


def cmd_init(args: argparse.Namespace) -> int:
    target = store_dir()
    target.mkdir(parents=True, exist_ok=True)
    copied = kept = saved = 0
    for seed in sorted(resources.files("shell_hub").joinpath("seeds").iterdir(), key=lambda p: p.name):
        if not seed.name.endswith(".yaml"):
            continue
        dest = target / seed.name
        if dest.exists() and not args.refresh:
            kept += 1
            continue
        text = seed.read_text(encoding="utf-8")
        try:
            # Compared as bytes: a file saved in another encoding is kept like any other, not decoded.
            if dest.exists() and dest.read_bytes().replace(b"\r\n", b"\n") != text.encode("utf-8"):
                backup = _free_backup(dest)
                dest.replace(backup)
                saved += 1
                print(f"{dest.name}: the file that was there is kept as {backup.name}")
            dest.write_text(text, encoding="utf-8", newline="\n")
        except OSError as exc:
            raise StoreError(f"{dest}: {exc}") from exc
        copied += 1
    print(f"{target}: {copied} seed files written, {kept} already there and left as they are")
    if saved:
        print("if you had changed one, its .bak holds your version: copy your recipes to local.yaml, each under "
              "an id of its own")
    print(f"keep it in git:   git -C \"{hub_home()}\" init")
    print("PowerShell:       add to $PROFILE:   Invoke-Expression (& hub shell-init pwsh | Out-String)")
    print("bash (Git Bash, WSL): add to ~/.bashrc:  eval \"$(hub shell-init bash)\"")
    return 0


def cmd_shell_init(args: argparse.Namespace) -> int:
    name = {"pwsh": "hub.ps1", "bash": "hub.bash", "zsh": "hub.zsh"}[args.shell]
    sys.stdout.write(resources.files("shell_hub").joinpath("shell", name).read_text(encoding="utf-8"))
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    shell = args.shell or detect_shell()
    path = Path(args.file) if args.file else history.history_file(shell)
    if path is None or not path.is_file():
        raise StoreError(f"no history file found for {shell}: pass --file")
    found = history.sort_history(path, args.recent)
    known = {" ".join(c.split()) for r in load() for c in r.variants.values()}
    total = found.read

    def age(seen: history.Seen) -> str:
        back = total - seen.last
        return "just now" if back < 20 else f"{back} lines ago"

    commands = [c for c in history.ordered(found.commands, args.sort) if c.count >= args.min_count]
    print(f"Commands, sorted by {args.sort} (= already a recipe)")
    for c in commands[: args.top]:
        mark = "=" if c.text in known else " "
        print(f"{c.count:>5} {mark} {c.text}")
        print(f"        last used {age(c)}")
    if not commands:
        print("      none typed at least", args.min_count, "times")
    places = history.ordered(found.places, args.sort)
    if places:
        moves = sum(p.count for p in places)
        print(f"\nPlaces: {moves} moves to {len(places)} folders. A bookmark serves these better than a recipe.")
        for p in places[: args.places]:
            print(f"{p.count:>5}   {p.text}")
            print(f"        last used {age(p)}")
    if found.tools:
        lines = sum(t.count for t in found.tools)
        print(f"\nLeft out: {lines} lines that an editor, an agent or a virtual environment writes by itself.")
        if args.tools:
            for t in history.ordered(found.tools, "count"):
                print(f"{t.count:>5}   {t.text}")
    span = f"the last {total} lines" if args.recent else f"{total} lines"
    print(f"{span} read from {path}, {found.dropped} dropped as possible secrets; nothing was written",
          file=sys.stderr)
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    entries = usage.entries()
    if not entries:
        print("no pick recorded yet")
        return 0
    days = Counter(e["at"][:10] for e in entries)
    print(f"{len(entries)} picks over {len(days)} days with use, first {min(days)}, last {max(days)}")
    print(f"{len(entries) / len(days):.1f} picks per day of use")
    for recipe_id, n in Counter(e["id"] for e in entries).most_common(10):
        print(f"{n:>5}  {recipe_id}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hub", description="One memory of favourite commands for every shell.")
    parser.add_argument("--version", action="version", version=f"hub {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    shells = sorted(FALLBACK)

    p = sub.add_parser("init", help="write the seed recipes into the store (never overwrites)")
    p.add_argument("--refresh", action="store_true",
                   help="write the seed files again from this version; your other files are left alone, "
                        "a seed file that differs is kept beside it as .bak")
    p.set_defaults(run=cmd_init)

    p = sub.add_parser("find", help="search recipes; prints each match with this shell's spelling")
    p.add_argument("words", nargs="*")
    p.add_argument("--shell", choices=shells)
    p.add_argument("--all", action="store_true", help="also recipes this shell cannot run")
    p.set_defaults(run=cmd_find)

    p = sub.add_parser("show", help="one recipe, every spelling; with --shell or -p, the command alone")
    p.add_argument("id")
    p.add_argument("--shell", choices=shells)
    p.add_argument("-p", "--param", action="append", metavar="name=value")
    p.set_defaults(run=cmd_show)

    p = sub.add_parser("pick", help="choose a recipe and print its command (used by the Ctrl+G binding)")
    p.add_argument("--shell", choices=shells)
    p.add_argument("--query", help="what to search (default: $HUB_QUERY)")
    p.set_defaults(run=cmd_pick)

    p = sub.add_parser("add", help="add a recipe to the store")
    p.add_argument("id")
    p.add_argument("intent")
    for shell in ("any", "bash", "zsh", "fish", "pwsh", "cmd", "nu"):
        p.add_argument(f"--{shell}", metavar="COMMAND")
    p.add_argument("-t", "--tag", action="append")
    p.add_argument("-p", "--param", action="append", metavar="name=default")
    p.add_argument("--danger", action="store_true", help="the command deletes or overwrites")
    p.add_argument("--notes")
    p.add_argument("--file", default="local", help="file of the store to add to (default: local.yaml)")
    p.add_argument("--force", action="store_true", help="add even when a variant looks like a secret")
    p.set_defaults(run=cmd_add)

    p = sub.add_parser("verify", help="record that a recipe works in a shell")
    p.add_argument("id")
    p.add_argument("--shell", choices=shells)
    p.add_argument("--undo", action="store_true")
    p.set_defaults(run=cmd_verify)

    p = sub.add_parser("missing", help="recipes with no spelling for a shell")
    p.add_argument("--shell", choices=shells)
    p.set_defaults(run=cmd_missing)

    p = sub.add_parser("translate", help="ask a model for a recipe's spelling in another shell, then confirm")
    p.add_argument("id")
    p.add_argument("--to", required=True, choices=shells)
    p.add_argument("--with", dest="with_", metavar="TRANSLATOR",
                   help="anthropic, or a command that reads stdin (default: $HUB_TRANSLATOR)")
    p.add_argument("--replace", action="store_true", help="propose again for a shell that has a spelling")
    p.add_argument("--dry-run", action="store_true", help="print the proposal, record nothing")
    p.set_defaults(run=cmd_translate)

    p = sub.add_parser("doctor", help="what this machine and shell give the hub; changes nothing")
    p.add_argument("--shell", choices=shells)
    p.set_defaults(run=cmd_doctor)

    p = sub.add_parser("check", help="validate the store")
    p.set_defaults(run=cmd_check)

    p = sub.add_parser("shell-init", help="print the key binding script of a shell")
    p.add_argument("shell", choices=["pwsh", "bash", "zsh"])
    p.set_defaults(run=cmd_shell_init)

    p = sub.add_parser("history", help="sort a history file: commands worth keeping, places, tool noise; writes nothing")
    p.add_argument("--shell", choices=shells)
    p.add_argument("--file")
    p.add_argument("--top", type=int, default=25, help="how many commands to show")
    p.add_argument("--min-count", type=int, default=2)
    p.add_argument("--sort", choices=("score", "count", "recent"), default="score",
                   help="score: often and still in use (default); count: most often; recent: last used first")
    p.add_argument("--recent", type=int, metavar="LINES", help="read only the last LINES of the file")
    p.add_argument("--places", type=int, default=8, help="how many folders to show")
    p.add_argument("--tools", action="store_true", help="show the lines left out as written by tools")
    p.set_defaults(run=cmd_history)

    p = sub.add_parser("stats", help="how often the picker is used")
    p.set_defaults(run=cmd_stats)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except StoreError as exc:
        print(f"hub: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
