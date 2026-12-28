# shell-hub: go to a folder, for bash (Git Bash, WSL, Linux).
# Load it from ~/.bashrc with:  eval "$(hub go --init bash)"
# Ctrl+O opens yazi here, or in the folder zoxide knows by the words typed on the line.
# The cd is placed on the line, never run.
__hub_go() {
  local cmd saved=
  # As for Ctrl+G: an ordinary terminal while the hub runs, then bash's own settings.
  if command -v stty >/dev/null 2>&1; then
    saved=$(stty -g </dev/tty 2>/dev/null) && stty sane </dev/tty 2>/dev/null
  fi
  cmd=$(HUB_QUERY="$READLINE_LINE" hub go --shell bash)
  local status=$?
  [ -n "$saved" ] && stty "$saved" </dev/tty 2>/dev/null
  if [ $status -eq 0 ] && [ -n "$cmd" ]; then
    READLINE_LINE=$cmd
    READLINE_POINT=${#cmd}
  fi
}
if [ "${BASH_VERSINFO[0]:-0}" -ge 4 ]; then
  bind -x '"\C-o": __hub_go'
else
  echo "hub: Ctrl+O needs bash 4 or newer, this is bash ${BASH_VERSION:-?}. Use zsh, or a newer bash." >&2
fi
