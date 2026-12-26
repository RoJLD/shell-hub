"""Propose a recipe's spelling for another shell with a language model.

The model only proposes. The caller shows the proposal to a person, who
decides whether it is recorded; a recorded proposal is never marked verified.

Two kinds of translator:

- `anthropic`: the Claude API through the official SDK (`pip install
  "shell-hub[anthropic]"`), credentials from the environment.
- any other value: a command that reads the prompt on stdin and writes the
  answer on stdout, such as `claude -p` or `ollama run <model>`.

`hub ask` and `hub explain` put their own questions to the same translators, through `ask_model`.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys

from . import refused
from .messages import t
from .secrets import looks_secret
from .store import PARAM, Recipe, StoreError

MODEL = "claude-opus-5-6"
NONE = "NONE"
TIMEOUT = 180

SHELL_NAMES = {
    "bash": "bash (GNU tools; also Git Bash and WSL)",
    "zsh": "zsh",
    "fish": "fish",
    "pwsh": "PowerShell (must work in Windows PowerShell 5.1 and PowerShell 7)",
    "cmd": "Windows cmd.exe",
    "nu": "Nushell",
}

# What a local reasoning model writes before its answer.
_THINKING = re.compile(r"\A\s*(<think>.*?</think>|Thinking\.\.\.\n.*?\n\.\.\.done thinking\.)", re.DOTALL)
_FENCE = re.compile(r"^```[\w-]*\n(.*?)\n```$", re.DOTALL)


def build_prompt(recipe: Recipe, target: str) -> str:
    known = "\n".join(f"[{shell}]\n{command}" for shell, command in recipe.variants.items() if command.strip())
    name = SHELL_NAMES.get(target, target)
    turned_down = refused_text(refused.commands(recipe.id, target))
    params = ", ".join("{{" + name + "}}" for name in recipe.params) or "none"
    return (
        f"Translate a shell command to {name}.\n\n"
        f"What the command is for: {recipe.intent}\n\n"
        f"Known spellings:\n{known}\n\n"
        f"Parameters: {params}. A parameter is written between double braces. Keep every parameter "
        "exactly as written, double braces included, wherever its value belongs.\n\n"
        "Answer with the command alone: no explanation, no code fence, no prompt sign. Use only what "
        "ships with the shell or the operating system, unless the known spellings already rely on a "
        "program such as git or docker. The command must do the same thing, not more: never add a "
        f"deletion or an overwrite. A longer command is fine. Only when nothing in {target} can do this, "
        f"answer with the single word {NONE}.\n\n"
        "For example, wc -l {{file}} in bash is (Get-Content {{file}}).Count in PowerShell and "
        "find /c /v \"\" {{file}} in cmd."
        f"{turned_down}\n\nThe {name} command:"
    )


def refused_text(commands: list[str]) -> str:
    """The part of a question that keeps a model from giving again what a person refused."""
    if not commands:
        return ""
    return ("\n\nA person refused these answers. Do not give one of them again, find another way:\n"
            + "\n".join(commands[-10:]))


def clean(answer: str) -> str:
    """The command out of a model's answer: fences and surrounding blank space removed."""
    text = _THINKING.sub("", answer).strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1).strip()
    if text.startswith("`") and text.endswith("`") and "\n" not in text:
        text = text.strip("`").strip()
    return text


def check(recipe: Recipe, target: str, proposal: str) -> list[str]:
    """Why a proposal cannot be recorded; empty when it can."""
    if not proposal or proposal.upper() == NONE:
        return [t("the model found no faithful equivalent in {target}", target=target)]
    out = []
    used = set(PARAM.findall(proposal))
    unknown = sorted(used - set(recipe.params))
    if unknown:
        out.append(t("the proposal uses parameters the recipe does not have: {names}", names=', '.join(unknown)))
    source = set()
    for command in recipe.variants.values():
        source.update(PARAM.findall(command))
    missing = sorted(source - used)
    if missing:
        out.append(t("the proposal drops parameters: {names}", names=', '.join(missing)))
    return out


def _via_anthropic(prompt: str) -> str:
    try:
        import anthropic
    except ImportError as exc:
        raise StoreError(t('the anthropic translator needs: pip install "shell-hub[anthropic]"')) from exc
    client = anthropic.Anthropic()
    try:
        response = client.beta.messages.create(
            model=os.environ.get("HUB_MODEL") or MODEL,
            max_tokens=16000,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.AuthenticationError as exc:
        raise StoreError(t("no valid Claude API credentials: run `ant auth login` or set ANTHROPIC_API_KEY")) from exc
    except anthropic.RateLimitError as exc:
        raise StoreError(t("the Claude API is rate limited: try again later")) from exc
    except anthropic.APIStatusError as exc:
        raise StoreError(t("the Claude API answered {status}: {message}", status=exc.status_code,
                           message=exc.message)) from exc
    except anthropic.APIConnectionError as exc:
        raise StoreError(t("the Claude API could not be reached")) from exc
    if response.stop_reason == "refusal":
        raise StoreError(t("the model declined to answer"))
    if response.stop_reason == "max_tokens":
        raise StoreError(t("the model's answer was cut off"))
    return "".join(block.text for block in response.content if block.type == "text")


_ESCAPES = re.compile(r"\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\)|.)")
_CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")


def printable(text: str) -> str:
    """Text safe to print: no terminal escape, no control character, no invisible mark."""
    return _CONTROL.sub("", _ESCAPES.sub("", text.replace("\r\n", "\n")))


def _via_command(spec: str, prompt: str) -> str:
    argv = shlex.split(spec, posix=os.name != "nt")
    if os.name == "nt":  # the non-POSIX split keeps the quotes around a quoted path
        argv = [a[1:-1] if len(a) >= 2 and a[0] == a[-1] == '"' else a for a in argv]
    if not argv:
        raise StoreError(t("the translator command is empty"))
    program = shutil.which(argv[0])
    if program is None:
        raise StoreError(t("translator not found on PATH: {program}", program=argv[0]))
    try:
        done = subprocess.run([program, *argv[1:]], input=prompt, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise StoreError(t("the translator gave no answer in {seconds} seconds: {spec}", seconds=TIMEOUT,
                           spec=spec)) from exc
    except OSError as exc:
        raise StoreError(t("the translator could not be started: {exc}", exc=exc)) from exc
    if done.returncode != 0:
        # `ollama run` draws its waiting sign on stderr, before the error
        detail = (printable(done.stderr) or printable(done.stdout)).strip().splitlines()[-1:] or [t("no output")]
        raise StoreError(t("the translator failed ({code}): {detail}", code=done.returncode,
                           detail=detail[0]))
    return done.stdout


def default_translator() -> str:
    """$HUB_TRANSLATOR, else the anthropic SDK when installed, else `claude -p` when on PATH."""
    chosen = os.environ.get("HUB_TRANSLATOR")
    if chosen:
        return chosen
    try:
        import anthropic  # noqa: F401
        return "anthropic"
    except ImportError:
        pass
    if shutil.which("claude"):
        return "claude -p"
    raise StoreError(
        t("no translator: set HUB_TRANSLATOR (for example `ollama run <model>` or `claude -p`), "
          'or pip install "shell-hub[anthropic]"')
    )


def ask_model(prompt: str, translator: str, what: str = "") -> str:
    """The model's raw answer. `what` is said on stderr while the person waits."""
    if looks_secret(prompt):
        raise StoreError(t("the question looks like it holds a secret: nothing was sent"))
    if what:
        wait = "" if translator == "anthropic" else t(", up to {seconds} seconds", seconds=TIMEOUT)
        print(t("hub: asking {translator} {what}{wait}...", translator=translator, what=what, wait=wait),
              file=sys.stderr, flush=True)
    return _via_anthropic(prompt) if translator == "anthropic" else _via_command(translator, prompt)


def propose(recipe: Recipe, target: str, translator: str | None = None, quiet: bool = False) -> str:
    """The model's proposal for this shell, cleaned; not yet checked."""
    what = "" if quiet else t("for the {target} spelling of {id}", target=target, id=recipe.id)
    return clean(ask_model(build_prompt(recipe, target), translator or default_translator(), what))
