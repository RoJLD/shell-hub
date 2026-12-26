- Ctrl+G without fzf opens a built-in picker: the list narrows while you type, the arrows move, Enter chooses,
  Esc cancels, Tab shows where the recipe was checked and its note. `HUB_PICKER=list` brings back the numbered
  list, `HUB_PICKER=builtin` uses the built-in picker even when fzf is installed. On Windows it needs a real
  console (Windows Terminal, the PowerShell window); in Git Bash the numbered list is kept.
- The picker shows `✓` for a recipe checked in this shell, `!` for one that deletes or overwrites, and its tags.
- bash: at the picker's questions, what you type is shown again and Enter is taken. bash left the terminal raw
  while the key binding ran.
- Ctrl+G is now tested in a real terminal for bash, zsh and PowerShell 7.
- A parameter with choices shows them numbered: type the number or the value. A fixed list asks again for a
  value it does not hold; a list a command produced still takes any value.
- A recipe is found by its alias in the picker and in `hub find`.
- When nothing matches but a recipe would if its program were installed, the picker names that program.
- bash 3, the one macOS ships, cannot bind Ctrl+G: loading the binding now says so instead of binding a key
  that does nothing. zsh, the default shell of macOS, is not concerned.
