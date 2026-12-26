# Change notes

A lot never edits `CHANGELOG.md` or the version number: two lots doing so at once would conflict.
Instead it adds one file here, `changes/<lot>-<subject>.md`, with the lines a user should read:

```
- `hub edit <id>` opens a recipe in the editor.
```

At merge time, the thread that merges runs `python tools/release.py 0.4.0`. It moves every note into
`CHANGELOG.md` under the new version, sets the version in `src/shell_hub/__init__.py` and empties this folder.
A change no user can see needs no note.
