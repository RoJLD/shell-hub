# shell-hub for bash (Git Bash, WSL, Linux, macOS).
# Load it from ~/.bashrc with:  eval "$(hub shell-init bash)"
# Ctrl+G opens the picker; what is typed on the line is the search.
# The chosen command is placed on the line, never run.
__hub_pick() {
  local cmd
  cmd=$(hub pick --shell bash --query="$READLINE_LINE") || return
  if [ -n "$cmd" ]; then
    READLINE_LINE=$cmd
    READLINE_POINT=${#cmd}
  fi
}
bind -x '"\C-g": __hub_pick'
