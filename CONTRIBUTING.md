# Working on shell-hub in parallel lots

The work is cut into lots (`notes/graph/nodes/lot-*.yaml`). Several lots move at the same time, each on its
own branch. These rules keep two lots from editing the same file.

## One owner per file

Each lot file starts with an `Owns:` line. A lot edits only what it owns, plus the new files it creates.
If a lot needs a change in a file of another lot, it asks that lot; it does not write the change.

| Lot | Owns |
|---|---|
| 0 ground | `cli.py`, `commands/_common.py`, the layout of `tests/`, `changes/`, `tools/`, this file |
| A picker | `commands/pick.py`, `commands/shell_init.py`, `picker.py`, `search.py`, `shell/`, `tests/test_pick.py`, `tests/test_search.py` |
| B store | `store.py`, `commands/add.py`, `init.py`, `verify.py`, `check.py`, `show.py`, `find.py`, `seeds/`, `tests/test_store.py` |
| C history | `history.py`, `usage.py`, `commands/history.py`, `commands/stats.py`, `tests/test_history.py` |
| D model | `translate.py`, `commands/translate.py`, `commands/missing.py`, `tests/test_translate.py` |
| E quality | `.github/`, `pyproject.toml`, `tests/smoke_seeds.py`, `secrets.py`, `tests/test_secrets.py`, `commands/doctor.py` |
| F docs | `README.md`, `README.en.md`, `docs/` except `docs/specs/`, `messages.py`, `french.py`, `tests/test_messages.py`, `tests/test_docs.py` |

`tests/conftest.py` and `tests/helpers.py` are shared: add to them, do not change what is there.

## A command is a file

`src/shell_hub/commands/<name>.py` with a `register(sub)` function is a command; `cli.py` finds it by itself.
Adding a command never touches a shared file. Tests of a new command go in a new `tests/test_<name>.py`.

## Every text in two languages

A text the user reads goes through `t()` from `messages.py`, in English, with named values:
`t("{id} added to {path}", id=recipe.id, path=path)`, never an f-string. Its French goes in `french.py`, under the
same English text: any lot adds its own lines there, in the part of its module. The help texts of a command are
translated when shown: write them as plain English, and add their French too. `python -m shell_hub.messages` lists
the `t()` texts that have no French, and the tests fail while a `t()` text or a help text has none.

## No version, no changelog in a lot

A lot does not edit `src/shell_hub/__init__.py` or `CHANGELOG.md`. It adds `changes/<lot>-<subject>.md`
(see `changes/README.md`). The version is set once, at merge, by `python tools/release.py <version>`.

## The graph

A lot edits only its own node and edge files in `notes/graph/`, to set an item to `doing` or `done`.
It does not regenerate `notes/kanban_graph.md` and `notes/roadmap_graph.md`: the thread that merges does,
with `research_graph --store notes/graph --repo-root . kanban --write`.

## Branches and merges

One branch per lot and subject, `lot-<letter>-<subject>`, cut from `main`. Before asking for the merge,
rebase on `main`, and see `python -m pytest -q` and `python tests/smoke_seeds.py` pass.
Merges into `main` are fast-forward, one lot at a time, with the owner's agreement.

## Nothing personal

The repository is public. No name, machine, host, path or project of a real person goes in the code, the
tests, the seeds or the notes. A user's own recipes, history and usage log stay in their private `~/.hub`.
