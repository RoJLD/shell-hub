"""The `hub` command: the parser, and the commands found in `shell_hub.commands`."""

from __future__ import annotations

import argparse
import contextlib
import errno
import importlib
import os
import pkgutil
import re
import sys

from . import __version__, commands, messages
from .errors import StoreError


class _Parser(argparse.ArgumentParser):
    """The parser of one command. An error that lists the commands needs them all."""

    def error(self, message):
        build_parser().error(message)


def _root(kind: type[argparse.ArgumentParser]) -> tuple[argparse.ArgumentParser, argparse._SubParsersAction]:
    parser = kind(prog="hub", description="One memory of favourite commands for every shell.")
    parser.add_argument("--version", action="version", version=f"hub {__version__}")
    return parser, parser.add_subparsers(dest="command", parser_class=argparse.ArgumentParser)


def _parser_for(argv: list[str]) -> argparse.ArgumentParser:
    """The parser this line needs. Loading every command takes most of the hub's time: load the one that is named."""
    if argv == ["--version"]:
        return _root(_Parser)[0]
    if argv and re.fullmatch(r"[a-z]+(-[a-z]+)*", argv[0]):
        name = f"{commands.__name__}.{argv[0].replace('-', '_')}"
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError as exc:
            if exc.name != name:
                raise
        else:
            parser, sub = _root(_Parser)
            module.register(sub)
            messages.dress(parser)
            return parser
    return build_parser()


def build_parser() -> argparse.ArgumentParser:
    """The parser of every command."""
    parser, sub = _root(argparse.ArgumentParser)
    for info in sorted(pkgutil.iter_modules(commands.__path__), key=lambda m: m.name):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{commands.__name__}.{info.name}")
        if hasattr(module, "register"):
            module.register(sub)
    messages.dress(parser)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else argv
    parser = _parser_for(argv)
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        code = args.run(args)
        sys.stdout.flush()
        return code
    except KeyboardInterrupt:
        print(file=sys.stderr)
        return 130
    except (StoreError, OSError) as exc:
        if isinstance(exc, OSError) and exc.filename is None:
            _give_up_stdout()
            # The reader left, as in `hub find | head`: nobody to tell. Windows calls it an invalid argument.
            if isinstance(exc, BrokenPipeError) or (sys.platform == "win32" and exc.errno == errno.EINVAL):
                return 1
        print(f"hub: {exc}", file=sys.stderr)
        return 2


def _give_up_stdout() -> None:
    """Python flushes stdout once more on its way out: give what is left a place to go."""
    with contextlib.suppress(OSError, ValueError):  # not a real file
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


if __name__ == "__main__":
    sys.exit(main())
