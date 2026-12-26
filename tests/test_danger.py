from importlib import resources
from pathlib import Path

import pytest

from shell_hub import danger
from shell_hub.store import load


@pytest.mark.parametrize("shell, command, expected", [
    ("bash", "rm -rf build", ["deletes"]),
    ("bash", "sudo rm x", ["deletes"]),
    ("bash", "cd /tmp && rm x", ["deletes"]),
    ("bash", "find . -name '*.pyc' -exec rm {} +", ["deletes"]),
    ("bash", "find . -name '*.pyc' -delete", ["deletes"]),
    ("bash", "ls | xargs -n 1 rm", ["deletes"]),
    ("bash", "bash -c 'rm x'", ["deletes"]),
    ("bash", "/bin/rm x", ["deletes"]),
    ("bash", "for f in *; do rm \"$f\"; done", ["deletes"]),
    ("bash", "crontab -r", ["deletes"]),
    ("pwsh", "Get-ChildItem *.log | Remove-Item", ["deletes"]),
    ("cmd", 'powershell -Command "Remove-Item x"', ["deletes"]),
    ("cmd", "for %f in (*.log) do del %f", ["deletes"]),
    ("cmd", "cmd /c del x", ["deletes"]),
    ("any", "git reset --hard HEAD~1", ["deletes"]),
    ("any", "git -C repo clean -fd", ["deletes"]),
    ("any", "git push --force-with-lease", ["deletes"]),
    ("any", "git branch -D old", ["deletes"]),
    ("any", "docker system prune -a", ["deletes"]),
    ("any", "kubectl delete pod x", ["deletes"]),
    ("bash", "sort a > b", ["overwrites"]),
    ("bash", "sort a >| b", ["overwrites"]),
    ("bash", "sed -i s/a/b/ f", ["overwrites"]),
    ("bash", "dd if=a of=b", ["overwrites"]),
    ("bash", "ls | tee f", ["overwrites"]),
    ("bash", "cp -rf a b", ["overwrites"]),
    ("pwsh", "Get-Date | Out-File x", ["overwrites"]),
    ("pwsh", "Set-Content x y", ["overwrites"]),
    ("nu", "ls | save -f x", ["overwrites"]),
    ("nu", "ls o> x", ["overwrites"]),
    ("bash", "kill -9 12", ["kills"]),
    ("bash", "lsof -ti :80 | xargs -r kill", ["kills"]),
    ("cmd", "taskkill /PID 3 /F", ["kills"]),
    ("bash", "rm x; ls > y", ["deletes", "overwrites"]),
])
def test_guess_names_what_the_command_does(shell, command, expected):
    assert danger.guess(command, shell) == expected


@pytest.mark.parametrize("shell, command", [
    ("bash", 'grep "rm " file'),
    ("bash", "ls rm"),
    ("bash", "ls >> log"),
    ("bash", "ls > /dev/null 2>&1"),
    ("bash@windows", "(echo > /dev/tcp/host/80)"),
    ("cmd", "dir > nul"),
    ("pwsh", "Get-Process > $null"),
    ("bash", "awk '$3 > 5' f"),
    ("bash", "[[ a > b ]] && ls"),
    ("bash", "diff <(ls a) <(ls b)"),
    ("nu", "ls | where size > 10kb"),
    ("bash", "ls | tee -a f"),
    ("pwsh", "Clear-Host"),
    ("pwsh", "Get-Date | Out-File -Append x"),
    ("any", 'git commit -m "clean up"'),
    ("any", "docker run --rm -it alpine sh"),
    ("any", 'docker ps --format "{{.Names}}"'),
    ("bash", "sed s/-i/x/ f"),
])
def test_guess_says_nothing_of_a_harmless_command(shell, command):
    assert danger.guess(command, shell) == []


def test_guess_agrees_with_the_seeds():
    for recipe in load(Path(str(resources.files("shell_hub").joinpath("seeds")))):
        for shell, command in recipe.variants.items():
            assert bool(danger.guess(command, shell)) == recipe.danger, (recipe.id, shell)
