- `hub fav <id>` pins a recipe at the top of the picker, and Ctrl+F does it on the selected line; `hub fav` lists your
  favourites. `hub sync` takes them to your other machines.
- `hub script` makes a script of commands you already ran, taken from the history of the shell or, with `--session`, from
  a session: choose them by number, keep the parameters it proposes, and find the script again with Ctrl+G. A step that
  fails stops the rest. `hub script --list` lists them.
- A file that holds a script is in format 3. An older hub refuses it and asks to be updated: with `hub sync`, update every
  machine first.
