# shell-hub for zsh.
# Load it from ~/.zshrc with:  eval "$(hub shell-init zsh)"
# Ctrl+G opens the picker; what is typed on the line is the search.
# The chosen command is placed on the line, never run.
__hub_pick() {
  local cmd
  cmd=$(hub pick --shell zsh --query="$BUFFER" </dev/tty) || { zle reset-prompt; return }
  if [[ -n $cmd ]]; then
    BUFFER=$cmd
    CURSOR=${#BUFFER}
  fi
  zle reset-prompt
}
zle -N __hub_pick
bindkey '^G' __hub_pick
