- Ctrl+G without fzf opens a built-in picker: the list narrows while you type, the arrows move, Enter chooses,
  Esc cancels, Tab shows where the recipe was checked and its note. `HUB_PICKER=list` brings back the numbered
  list, `HUB_PICKER=builtin` uses the built-in picker even when fzf is installed. On Windows it needs a real
  console (Windows Terminal, the PowerShell window); in Git Bash the numbered list is kept.
- The picker shows `✓` for a recipe checked in this shell, `!` for one that deletes or overwrites, and its tags.
- bash: at the picker's questions, what you type is shown again and Enter is taken. bash left the terminal raw
  while the key binding ran.
- Ctrl+G is now tested in a real terminal for bash, zsh and PowerShell 7.
