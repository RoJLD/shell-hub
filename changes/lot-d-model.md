- `hub translate --all --to <shell>` asks a model for every spelling this shell lacks, then shows them one by one:
  yes, no, later or quit.
- `hub ask "what I want to do"` asks a model for a new recipe, one command per shell, and records it after a yes.
- `hub explain "<command>"`, or `hub explain <id>`, says what a command does piece by piece, and names the options the
  explanation leaves out. The answer is in the language of the system; `HUB_LANG` changes it.
- A proposal is read by its shell when that shell is installed (bash, zsh, fish, PowerShell, Nushell), without being
  run, and refused when the shell cannot read it. It is refused too when it holds characters a terminal does not show.
- A proposal that seems to delete, overwrite or kill is announced, and recording it marks the recipe as dangerous.
- A refused proposal is kept in `~/.hub/refused.jsonl` and not proposed again; `--retry` forgets the refusals. At the
  question of `hub translate`, `n` refuses for good and Enter only leaves it for later.
- A question that looks like it holds a secret is not sent to the model.
- Small local models give up less often: the question holds an example, and asks for a longer command before `NONE`.
