# shell-hub: loaded by `hub sessions` in the bash (Git Bash or WSL) of a session, in place of ~/.bashrc.
# First what a login shell loads, as Git Bash and WSL start one; then the reports of the session.
[ -r /etc/profile ] && . /etc/profile
for __hub_file in ~/.bash_profile ~/.bash_login ~/.profile ~/.bashrc; do
    if [ -r "$__hub_file" ]; then
        . "$__hub_file"
        break
    fi
done
unset __hub_file

__hub_mark=$HUB_SESSION_MARK
if [ -n "$HUB_SESSION_FOLDER" ]; then cd "$HUB_SESSION_FOLDER" || true; fi  # bash says when it is gone
if [ -n "$HUB_SESSION_VENV" ]; then
    for __hub_file in "$HUB_SESSION_VENV/Scripts/activate" "$HUB_SESSION_VENV/bin/activate"; do
        if [ -r "$__hub_file" ]; then . "$__hub_file"; fi
    done
    unset __hub_file
fi
__hub_pause=$HUB_SESSION_PAUSE
unset HUB_SESSION_PAUSE HUB_SESSION_MARK HUB_SESSION_SCRIPT HUB_SESSION_VENV HUB_SESSION_FOLDER

# The folder and the virtual environment, said when they change: base64 is a program, slow to start in Git Bash.
__hub_report() {
    local code=$? folder=$PWD
    [ -n "$__hub_pause" ] && sleep 0.05  # what the command wrote must be drawn first
    printf '\033]133;D;%s;aid=%s\007' "$code" "$__hub_mark"
    if [ -z "$__hub_was" ]; then  # the history is read after this file: at the first prompt, it is there
        __hub_was=$(HISTTIMEFORMAT='' builtin history 1)
        [[ $__hub_was =~ [0-9]+ ]] && __hub_was=first$BASH_REMATCH || __hub_was=first0
    fi
    if [ "$folder;$VIRTUAL_ENV" != "$__hub_said" ]; then
        __hub_said="$folder;$VIRTUAL_ENV"
        [ -n "$MSYSTEM" ] && folder=$(pwd -W)
        printf '\033]7733;%s;%s;%s\007' "$__hub_mark" "$(printf %s "$folder" | base64 | tr -d '\r\n')" \
            "$(printf %s "$VIRTUAL_ENV" | base64 | tr -d '\r\n')"
    fi
    return $code
}

# What was typed, said just before it runs. Its number tells whether the history took it: the number of the one before
# is kept by PS0, whose sums are done by the shell itself, while $(...) is a copy of it that ends at once.
__hub_typed() {
    local typed how=e prompt before after __hub_now='\!'
    __hub_now=${__hub_now@P}
    typed=$(HISTTIMEFORMAT='' builtin history 1)
    if [[ $typed =~ ^\ *([0-9]+)[*\ ]\ (.*)$ ]]; then
        typed=${BASH_REMATCH[2]}
        if [ "$__hub_was" = "$__hub_now" ] || [ "$__hub_was" = "first${BASH_REMATCH[1]}" ]; then
            # Not taken: the same as before, or not to be remembered. The hub tells by the spaces after the prompt.
            prompt=${PS1@P}
            while [[ $prompt == *$'\001'*$'\002'* ]]; do
                before=${prompt%%$'\001'*} after=${prompt#*$'\001'}
                prompt=$before${after#*$'\002'}
            done
            before=${prompt%"${prompt##*[! ]}"}
            how="n;$((${#prompt} - ${#before}))"
        fi
    else
        typed=
    fi
    typed=${typed//\\/\\\\}
    typed=${typed//$'\n'/\\x0a}
    typed=${typed//$'\e'/\\x1b}
    typed=${typed//$'\a'/\\x07}
    [ -n "$__hub_pause" ] && sleep 0.05
    printf '\033]7734;%s;%s;%s\007\033]133;C;aid=%s\007' "$__hub_mark" "$how" "$typed" "$__hub_mark"
}
PS0='$(__hub_typed)${__hub_mark:$((__hub_was=\!, 0)):0}'$PS0
PROMPT_COMMAND="__hub_report${PROMPT_COMMAND:+; $PROMPT_COMMAND}"
