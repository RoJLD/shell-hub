- `hub go` opens yazi, and prints the `cd` to the folder you leave it in. With words, it starts in the folder zoxide
  knows by them; without yazi, zoxide's folders are a numbered list. `hub go --init pwsh` (or `bash`, `zsh`) puts it
  on Ctrl+O, which writes the `cd` on the line and never runs it. A line that names no folder is left as it is.
- `hub wave` prints a button for Wave Terminal: it opens a new PowerShell on the picker, and the chosen command waits
  on its first line. It writes nothing: paste it after `wsh editconfig widgets.json`.
