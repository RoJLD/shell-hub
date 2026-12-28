- `hub` alone shows the help. Ctrl+C, a reader that leaves early (`hub find | head`), a full disk or a store that
  cannot be written end with one line or none, not with a traceback.
- An unknown id names the ids close to it, and `hub find` says when nothing matches, and how many recipes `--all`
  would show.
- `hub add` marks a command that deletes, overwrites or kills as dangerous by itself, and says so; `--no-danger` when it
  is wrong. `hub history --add` recognises more of them.
- `hub init` starts with the shell in use, then shows the shells found here (fish, Nushell and Clink too), and says when the Ctrl+G line is already in the profile.
  `hub doctor` says which profile loads it, and which picker is used without `fzf`.
- `hub sync` no longer takes the help of a parameter named `token` for a secret.
- In the window of Git Bash (mintty), Ctrl+G and every question of the hub no longer wait for ever without showing
  anything.
- `HUB_SHELL` with an unknown name is refused, and `hub history --recent` takes a number above 0 only.
