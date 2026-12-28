# shell-hub for Nushell (0.90 or newer).
# Save it once, then load it from config.nu:
#   hub shell-init nu | save -f ($nu.default-config-dir | path join hub.nu)
#   source ($nu.default-config-dir | path join hub.nu)        # this line goes in config.nu
# Ctrl+G opens the picker; what is typed on the line is the search.
# The chosen command is placed on the line, never run.
def __hub_pick [] {
    # The line goes through the environment, as in PowerShell: no quoting to get wrong.
    let picked = (with-env { HUB_QUERY: (commandline) } { ^hub pick --shell nu | complete })
    if $picked.exit_code == 0 {
        let command = ($picked.stdout | str trim --right)
        if ($command | is-not-empty) {
            commandline edit --replace $command
        }
    }
}
$env.config.keybindings = ($env.config.keybindings | append {
    name: hub_pick
    modifier: control
    keycode: char_g
    mode: [emacs vi_insert vi_normal]
    event: { send: executehostcommand, cmd: "__hub_pick" }
})
