- `hub history --add [WORD...]` turns a line of your history into a recipe: it proposes the parts that change (address,
  path, port...) as parameters, you keep, rename or refuse each one, and nothing is recorded without your yes.
- `hub history` reads fish, Nushell (text and SQLite) and cmd with Clink, and commands typed on several lines. Where
  the shell writes dates (zsh, fish, Nushell, bash with `HISTTIMEFORMAT`), age is in days and `--since DAYS` works.
- `hub history --zoxide` prints the lines that teach your frequent folders to zoxide. It runs nothing.
- `hub stats` counts by shell; `--never` lists the recipes nobody picked, `--empty` the searches that found nothing,
  `--gate` tells where gate G1 stands (30 days, one pick a day, 20 recipes added).
- The usage log starts a new file past 512 KB and keeps the last three; `hub stats --prune DAYS` forgets older entries.
