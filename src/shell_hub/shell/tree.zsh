# shell-hub: the folders in a pane beside, for zsh.
# Load it from ~/.zshrc with:  . ~/.hub/shell/tree.zsh
# Ctrl+T opens the pane, and closes it. Enter there chooses; Ctrl+T then places the cd or the path on the line,
# never run.
__hub_tree() {
  local text
  text=$(HUB_QUERY="$BUFFER" hub tree --shell zsh --owner $$ </dev/tty) || { zle reset-prompt; return }
  LBUFFER+=$text
  zle reset-prompt
}
# Before each prompt, tell the pane where the shell is.
__hub_tree_at() {
  local link=${HUB_HOME:-$HOME/.hub}/tree/$$
  [[ -d $link ]] && pwd >$link/at
  return 0
}
autoload -Uz add-zsh-hook
add-zsh-hook precmd __hub_tree_at
zle -N __hub_tree
bindkey '^T' __hub_tree
