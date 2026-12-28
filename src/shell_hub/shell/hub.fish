# shell-hub for fish (3.1 or newer).
# Load it from ~/.config/fish/config.fish with:  hub shell-init fish | source
# Ctrl+G opens the picker; what is typed on the line is the search.
# The chosen command is placed on the line, never run.
function __hub_pick
    # `string collect` keeps a command of several lines as one value.
    set -l cmd (hub pick --shell fish --query=(commandline | string collect) </dev/tty | string collect)
    if test $pipestatus[1] -eq 0; and test -n "$cmd"
        commandline -r -- $cmd
        commandline -f end-of-buffer
    end
    commandline -f repaint
end
bind \cg __hub_pick
bind -M insert \cg __hub_pick 2>/dev/null
