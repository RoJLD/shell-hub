- Several stores are read together, and the first that knows an id wins: yours (`~/.hub/recipes`), those of teams
  (each folder of `~/.hub/team/`, then `HUB_TEAM_STORES`), and the seeds.
- The seeds are read from the installed package: an upgrade brings the new ones by itself. After the upgrade, run
  `hub init` once: it takes out the copies an older version made, keeps what you had changed or verified, and leaves
  the old file as `.bak`. `hub init --refresh` is no longer needed.
- `hub verify` on a seed or a team recipe writes a mark in `~/.hub/marks.yaml`, not a copy of the recipe.
- `hub edit`, `hub rm` and `hub mv`. Editing a seed makes it yours; removing one hides it (`hub rm --undo`).
- `hub add --last` makes a recipe of the last command typed, and `-p port=8080` turns that value into a parameter.
  `hub add` also takes `--choices`, `--choices-from`, `--quote`, `--alias`, `--see-also` and `--needs`.
- `hub export` and `hub import` pass a set of recipes on as one file. An import replaces nothing unasked.
- `hub sync` keeps your store in a private git repo: it commits, takes, looks for secrets in the files and in the
  commits about to leave, and sends. It refuses a repo that anyone can read. Only the recipes and the marks leave.
- Recipes can have a spelling for one system (`bash@macos`), the programs they need (`needs`), other names (`aliases`)
  and related recipes (`see_also`). `hub find` leaves out a recipe whose program is not installed (`--all` shows it).
- Recipe files carry a format number. Older files are still read, and are rewritten the next time the hub changes them.
- 60 seed recipes instead of 37, with spellings for Nushell, fish and macOS where they differ.
- A recipe file that is not in UTF-8 is named, with what to do, instead of stopping on a Python error.
