# shell-hub: go to a folder, for zsh.
# Load it from ~/.zshrc with:  eval "$(hub go --init zsh)"
# Ctrl+O opens yazi here, or in the folder zoxide knows by the words typed on the line.
# The cd is placed on the line, never run.
__hub_go() {
  local cmd
  cmd=$(HUB_QUERY="$BUFFER" hub go --shell zsh </dev/tty) || { zle reset-prompt; return }
  if [[ -n $cmd ]]; then
    BUFFER=$cmd
    CURSOR=${#BUFFER}
  fi
  zle reset-prompt
}
zle -N __hub_go
bindkey '^O' __hub_go
