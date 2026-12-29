- `hub sessions open build --ssh me@server` opens a session on a server, in its tmux or Zellij, or finds it again. It works
  from Windows, Linux and macOS, and nothing of the hub is installed on the server.
- `hub sessions list --ssh me@server` lists the tmux and Zellij sessions of a server.
- On Windows, a session whose connection was cut stays in `hub sessions`; `hub sessions open <name>` connects again.
- On Windows, joining tmux on a server no longer types `61;6;7;21...` in its shell, as a plain `ssh` can.
