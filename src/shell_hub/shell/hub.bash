# shell-hub for bash (Git Bash, WSL, Linux, macOS).
# Load it from ~/.bashrc with:  eval "$(hub shell-init bash)"
# Ctrl+G opens the picker; what is typed on the line is the search.
# The chosen command is placed on the line, never run.
__hub_pick() {
  local cmd saved=
  # bash leaves the terminal raw while a bind -x function runs: typed keys are not shown and Enter
  # does not end a line. Give the picker an ordinary terminal, then put bash's settings back.
  if command -v stty >/dev/null 2>&1; then
    saved=$(stty -g </dev/tty 2>/dev/null) && stty sane </dev/tty 2>/dev/null
  fi
  cmd=$(hub pick --shell bash --query="$READLINE_LINE")
  local status=$?
  [ -n "$saved" ] && stty "$saved" </dev/tty 2>/dev/null
  if [ $status -eq 0 ] && [ -n "$cmd" ]; then
    READLINE_LINE=$cmd
    READLINE_POINT=${#cmd}
  fi
}
# bash 3 (the one macOS ships) has no READLINE_LINE: a key binding can neither read the line nor write to it.
if [ "${BASH_VERSINFO[0]:-0}" -ge 4 ]; then
  bind -x '"\C-g": __hub_pick'
else
  echo "hub: Ctrl+G needs bash 4 or newer, this is bash ${BASH_VERSION:-?}. Use zsh, or a newer bash." >&2
fi
