- The picker remembers the last value given to each parameter of a recipe and offers it: Enter repeats it.
  Kept in `values.json` of the hub's home; a value that looks like a secret is not kept.
- Search forgives a slip of the keyboard (`dokcer` finds docker) and knows words that mean the same in French
  and in English (`delete folder` finds « Supprimer un dossier »). The exact word still ranks first.
- `hub pick --copy`, and Ctrl+Y in the built-in picker, copy the command to the clipboard instead of placing it
  on the line (clip.exe, pbcopy, wl-copy, xclip or xsel; under WSL, the clipboard of Windows).
- A command of several lines reaches the line whole in every shell, without a stray carriage return under
  Git Bash.
- Ctrl+G for fish (`hub shell-init fish | source`) and for Nushell (`hub shell-init nu`), both run in a real
  terminal by the tests.
- Ctrl+G for cmd.exe with Clink (`hub shell-init clink`). Written from Clink's documentation and not yet run:
  no test here can start cmd.exe with Clink.
