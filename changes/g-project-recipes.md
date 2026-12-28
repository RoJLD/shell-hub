- A git repo can keep its own recipes in `.hub/`: `hub add ... --project` writes one there. They show only in that
  project, marked `@name`, and win over a recipe of the same id. `hub edit`, `mv` and `rm` change the project's file.
- The recipes of a repo are read only after `hub project trust`, which shows them; `hub project ignore` leaves them
  out. Their `choices_from` command is not run unless `HUB_TEAM_COMMANDS` is `1`.
- In a git repo, the picker and `hub find` put first, among equal matches, what you already picked in that repo. The
  usage log now keeps the name of the repo beside each pick; `hub project` shows it.
