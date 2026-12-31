# shell-hub: the folders in a pane beside, for bash (Git Bash, WSL, Linux).
# Load it from ~/.bashrc with:  . ~/.hub/shell/tree.bash
# Ctrl+T opens the pane, and closes it. Enter there chooses; Ctrl+T then places the cd or the path on the line,
# never run.
__hub_tree_owner=$$
[ -r "/proc/$$/winpid" ] && __hub_tree_owner=$(cat "/proc/$$/winpid")  # Git Bash numbers its processes itself
__hub_tree() {
  local text saved=
  # As for Ctrl+G: an ordinary terminal while the hub runs, then bash's own settings.
  if command -v stty >/dev/null 2>&1; then
    saved=$(stty -g </dev/tty 2>/dev/null) && stty sane </dev/tty 2>/dev/null
  fi
  text=$(HUB_QUERY="$READLINE_LINE" hub tree --shell bash --owner "$__hub_tree_owner")
  local status=$?
  [ -n "$saved" ] && stty "$saved" </dev/tty 2>/dev/null
  if [ $status -eq 0 ] && [ -n "$text" ]; then
    READLINE_LINE=${READLINE_LINE:0:READLINE_POINT}$text${READLINE_LINE:READLINE_POINT}
    READLINE_POINT=$((READLINE_POINT + ${#text}))
  fi
}
# Before each prompt, tell the pane where the shell is.
__hub_tree_at() {
  local status=$? link=${HUB_HOME:-$HOME/.hub}/tree/$__hub_tree_owner
  [ -d "$link" ] && { pwd -W 2>/dev/null || pwd; } >"$link/at"
  return $status
}
if [ "${BASH_VERSINFO[0]:-0}" -ge 4 ]; then
  case ";${PROMPT_COMMAND[*]};" in
    *__hub_tree_at*) ;;
    *) PROMPT_COMMAND="__hub_tree_at${PROMPT_COMMAND:+; $PROMPT_COMMAND}" ;;
  esac
  bind -x '"\C-t": __hub_tree'
else
  echo "hub: Ctrl+T needs bash 4 or newer, this is bash ${BASH_VERSION:-?}. Use zsh, or a newer bash." >&2
fi
