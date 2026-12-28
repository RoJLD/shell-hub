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
unset HUB_SESSION_MARK HUB_SESSION_SCRIPT HUB_SESSION_VENV HUB_SESSION_FOLDER

# The folder and the virtual environment, said when they change: base64 is a program, slow to start in Git Bash.
__hub_report() {
    local code=$? folder=$PWD
    if [ "$folder;$VIRTUAL_ENV" != "$__hub_said" ]; then
        __hub_said="$folder;$VIRTUAL_ENV"
        [ -n "$MSYSTEM" ] && folder=$(pwd -W)
        printf '\033]7733;%s;%s;%s\007' "$__hub_mark" "$(printf %s "$folder" | base64 | tr -d '\r\n')" \
            "$(printf %s "$VIRTUAL_ENV" | base64 | tr -d '\r\n')"
    fi
    return $code
}
PROMPT_COMMAND="__hub_report${PROMPT_COMMAND:+; $PROMPT_COMMAND}"
