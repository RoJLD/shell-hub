"""Propose a recipe's spelling for another shell with a language model.

The model only proposes. The caller shows the proposal to a person, who
decides whether it is recorded; a recorded proposal is never marked verified.

Two kinds of translator:

- `anthropic`: the Claude API through the official SDK (`pip install
  "shell-hub[anthropic]"`), credentials from the environment.
- any other value: a command that reads the prompt on stdin and writes the
  answer on stdout, such as `claude -p` or `ollama run <model>`.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys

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

_FENCE = re.compile(r"^```[\w-]*\n(.*?)\n```$", re.DOTALL)


def build_prompt(recipe: Recipe, target: str) -> str:
    known = "\n".join(f"[{shell}]\n{command}" for shell, command in recipe.variants.items())
    params = ", ".join("{{" + name + "}}" for name in recipe.params) or "none"
    return (
        f"Translate a shell command to {SHELL_NAMES.get(target, target)}.\n\n"
        f"What the command is for: {recipe.intent}\n\n"
        f"Known spellings:\n{known}\n\n"
        f"Parameters: {params}. A parameter is written between double braces. Keep every parameter "
        "exactly as written, double braces included, wherever its value belongs.\n\n"
        "Answer with the command alone: no explanation, no code fence, no prompt sign. Use only what "
        "ships with the shell or the operating system, unless the known spellings already rely on a "
        "program such as git or docker. The command must do the same thing, not more: never add a "
        f"deletion or an overwrite. If {target} has no faithful equivalent, answer with the single "
        f"word {NONE}."
    )


def clean(answer: str) -> str:
    """The command out of a model's answer: fences and surrounding blank space removed."""
    text = answer.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1).strip()
    if text.startswith("`") and text.endswith("`") and "\n" not in text:
        text = text.strip("`").strip()
    return text


def check(recipe: Recipe, target: str, proposal: str) -> list[str]:
    """Why a proposal cannot be recorded; empty when it can."""
    if not proposal or proposal.upper() == NONE:
        return [f"the model found no faithful equivalent in {target}"]
    out = []
    if looks_secret(proposal):
        out.append("the proposal looks like it holds a secret")
    used = set(PARAM.findall(proposal))
    unknown = sorted(used - set(recipe.params))
    if unknown:
        out.append(f"the proposal uses parameters the recipe does not have: {', '.join(unknown)}")
    source = set()
    for command in recipe.variants.values():
        source.update(PARAM.findall(command))
    missing = sorted(source - used)
    if missing:
        out.append(f"the proposal drops parameters: {', '.join(missing)}")
    return out


def _via_anthropic(prompt: str) -> str:
    try:
        import anthropic
    except ImportError as exc:
        raise StoreError('the anthropic translator needs: pip install "shell-hub[anthropic]"') from exc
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
        raise StoreError("no valid Claude API credentials: run `ant auth login` or set ANTHROPIC_API_KEY") from exc
    except anthropic.RateLimitError as exc:
        raise StoreError("the Claude API is rate limited: try again later") from exc
    except anthropic.APIStatusError as exc:
        raise StoreError(f"the Claude API answered {exc.status_code}: {exc.message}") from exc
    except anthropic.APIConnectionError as exc:
        raise StoreError("the Claude API could not be reached") from exc
    if response.stop_reason == "refusal":
        raise StoreError("the model declined to translate this command")
    if response.stop_reason == "max_tokens":
        raise StoreError("the model's answer was cut off")
    return "".join(block.text for block in response.content if block.type == "text")


def _via_command(spec: str, prompt: str) -> str:
    argv = shlex.split(spec, posix=os.name != "nt")
    if os.name == "nt":  # the non-POSIX split keeps the quotes around a quoted path
        argv = [a[1:-1] if len(a) >= 2 and a[0] == a[-1] == '"' else a for a in argv]
    if not argv:
        raise StoreError("the translator command is empty")
    program = shutil.which(argv[0])
    if program is None:
        raise StoreError(f"translator not found on PATH: {argv[0]}")
    try:
        done = subprocess.run([program, *argv[1:]], input=prompt, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise StoreError(f"the translator gave no answer in {TIMEOUT} seconds: {spec}") from exc
    except OSError as exc:
        raise StoreError(f"the translator could not be started: {exc}") from exc
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip().splitlines()[-1:] or ["no output"]
        raise StoreError(f"the translator failed ({done.returncode}): {detail[0]}")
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
        "no translator: set HUB_TRANSLATOR (for example `ollama run <model>` or `claude -p`), "
        'or pip install "shell-hub[anthropic]"'
    )


def propose(recipe: Recipe, target: str, translator: str | None = None) -> str:
    """The model's proposal for this shell, cleaned; not yet checked."""
    translator = translator or default_translator()
    prompt = build_prompt(recipe, target)
    wait = "" if translator == "anthropic" else f", up to {TIMEOUT} seconds"
    print(f"hub: asking {translator} for the {target} spelling of {recipe.id}{wait}...", file=sys.stderr, flush=True)
    answer = _via_anthropic(prompt) if translator == "anthropic" else _via_command(translator, prompt)
    return clean(answer)
