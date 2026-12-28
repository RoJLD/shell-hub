"""Run the seed recipes that kill, follow, or need a server, a network, a daemon or a terminal.

Not a pytest file: CI runs it beside `tests/smoke_seeds.py`, which runs all the others. Each case brings what its
recipe needs (a process to kill, a file that grows, a web server on this machine) and looks at the effect, not only
at the exit code. What this machine does not have is skipped, with the reason.

    python tests/smoke_live.py [--json FILE] [--only ID ...]

Containers are started and removed under a name of their own (`hub-smoke-...`); a Kubernetes cluster is only read, and only when it is
the throwaway one CI makes (context `kind-hub-smoke`).
"""

from __future__ import annotations

import argparse
import contextlib
import http.server
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

from smoke_seeds import env_for, runners, script_text

from shell_hub.store import Recipe, load

WINDOWS = os.name == "nt"
CONTAINER = f"hub-smoke-{os.getpid()}"
CLUSTER = "kind-hub-smoke"
IMAGE = "busybox:stable"
POSIX_SHELLS = ("bash", "zsh", "fish")


class Skip(Exception):
    """This machine cannot show whether the recipe works."""


def expect(condition: object, why: str) -> None:
    if not condition:
        raise AssertionError(why)


def answers(*command: str) -> str | None:
    """What a command prints, None when it is missing or fails."""
    if not shutil.which(command[0]):
        return None
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def stop_tree(process: subprocess.Popen) -> None:
    """Stop a shell and what it started, and nothing else."""
    if process.poll() is None:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    process.wait(timeout=20)


class Box:
    """One recipe in one shell, in a folder of its own."""

    def __init__(self, recipe: Recipe, runner: str, folder: Path) -> None:
        self.recipe, self.runner, self.folder = recipe, runner, folder
        self.shell, self.argv, self.suffix = runners()[runner]
        self.env = env_for(runner, dict(os.environ))
        self.command = ""

    def start(self, values: dict[str, str], before: str = "", after: str = "", **popen) -> subprocess.Popen:
        self.command = self.recipe.render(self.shell, values)
        script = self.folder / f"case{self.suffix}"
        lines = "\n".join(part for part in (before, self.command, after) if part)
        script.write_text(script_text(self.shell, lines), encoding="utf-8", newline="")
        options: dict = {"cwd": self.folder, "env": self.env, "stdin": subprocess.DEVNULL,
                         "stderr": subprocess.STDOUT, "start_new_session": not WINDOWS, **popen}
        return subprocess.Popen([*self.argv, str(script)], **options)

    def run(self, values: dict[str, str], before: str = "", after: str = "") -> str:
        """Run to the end; the output, once the exit code is 0."""
        process = self.start(values, before, after, stdout=subprocess.PIPE)
        try:
            raw, _ = process.communicate(timeout=90)
        except subprocess.TimeoutExpired:
            stop_tree(process)
            raise AssertionError("still running after 90 s") from None
        output = raw.decode("utf-8", "replace").strip()
        expect(process.returncode == 0, f"rc={process.returncode}\n{output}")
        return output

    def follow(self, values: dict[str, str], first: str, then: Callable[[], object], second: str) -> str:
        """Start a recipe that does not end: see `first`, do `then`, see `second`, stop it."""
        log = self.folder / "followed.txt"
        with log.open("wb") as out:
            process = self.start(values, stdout=out)
            try:
                for wanted in (first, second):
                    end = time.monotonic() + 45
                    while wanted not in log.read_text(encoding="utf-8", errors="replace"):
                        seen = log.read_text(encoding="utf-8", errors="replace")
                        expect(process.poll() is None, f"ended by itself, rc={process.poll()}\n{seen}")
                        expect(time.monotonic() < end, f"{wanted!r} not seen in 45 s\n{seen}")
                        time.sleep(0.1)
                    if wanted == first:
                        then()
            finally:
                stop_tree(process)
        return log.read_text(encoding="utf-8", errors="replace")


def sleeper(folder: Path) -> subprocess.Popen:
    """A process that does nothing for two minutes, under a name no other program has."""
    if WINDOWS:
        program = folder / "hubsleeper.exe"
        shutil.copy(Path(os.environ["SystemRoot"]) / "System32" / "PING.EXE", program)
        return subprocess.Popen([str(program), "-n", "120", "127.0.0.1"], stdout=subprocess.DEVNULL)
    link = folder / "hubsleeper"
    link.symlink_to(Path(sys.executable).resolve())
    # The name again as an argument: on macOS, Python starts itself anew and loses the name of the link.
    return subprocess.Popen([str(link), "-c", "import time; time.sleep(120)", "hubsleeper"])


def killed(box: Box, values: Callable[[subprocess.Popen], dict[str, str]]) -> None:
    process = sleeper(box.folder)
    try:
        time.sleep(0.5)
        expect(process.poll() is None, "the process to kill did not start")
        box.run(values(process))
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            raise AssertionError("the process is still there") from None
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def kill_pid(box: Box) -> None:
    killed(box, lambda process: {"pid": str(process.pid)})


def kill_name(box: Box) -> None:
    if box.shell == "pwsh" and sys.platform == "darwin":
        raise Skip("macOS names a process after the file behind the link")
    killed(box, lambda _: {"name": "hubsleeper"})


def tail_follow(box: Box) -> None:
    journal = box.folder / "a b.log"
    journal.write_text("one\ntwo\nthree\n", encoding="utf-8", newline="\n")

    def grow() -> None:
        time.sleep(2)  # PowerShell shows the end of the file first, and only then starts to watch it
        with journal.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("later\n")

    seen = box.follow({"file": "a b.log", "lines": "2"}, "three", grow, "later")
    expect("two" in seen and "one" not in seen, f"not the last two lines first\n{seen}")


def port_listen(box: Box) -> None:
    if box.shell in POSIX_SHELLS and not shutil.which("ss"):
        raise Skip("no ss here (Git Bash, macOS)")
    if box.shell == "pwsh" and not WINDOWS:
        raise Skip("Get-NetTCPConnection is only on Windows")
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = str(server.getsockname()[1])
        expect(re.search(rf"\b{port}\b", box.run({"port": port})), "the port is not shown")


class Page(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self) -> None:
        self.send_response(200)
        self.send_header("X-Hub-Smoke", self.path)
        self.send_header("Content-Length", "6")
        self.end_headers()

    def do_GET(self) -> None:
        self.do_HEAD()
        self.wfile.write(b"hello\n")

    def log_message(self, *_) -> None:
        pass


def served(box: Box, values: dict[str, str]) -> str:
    box.env.update(NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            return box.run({"url": f"http://127.0.0.1:{server.server_port}/a?b=1&c=2", **values})
        finally:
            server.shutdown()


def download(box: Box) -> None:
    served(box, {"file": "le fichier.txt"})
    got = box.folder / "le fichier.txt"
    expect(got.is_file() and got.read_bytes() == b"hello\n", "the file is not the one served")


def http_headers(box: Box) -> None:
    if box.shell == "pwsh" and not WINDOWS:
        raise Skip("curl.exe is only on Windows")
    expect("X-Hub-Smoke: /a?b=1&c=2" in served(box, {}), "the header is not shown, or the address was cut")


def dns_lookup(box: Box) -> None:
    if box.shell in POSIX_SHELLS and not shutil.which("dig"):
        raise Skip("no dig here")
    if box.shell == "pwsh" and not WINDOWS:
        raise Skip("Resolve-DnsName is only on Windows")
    try:
        address = socket.gethostbyname("github.com")
    except OSError:
        raise Skip("no name server answers here") from None
    expect(re.search(r"\b\d+\.\d+\.\d+\.\d+\b", box.run({"host": "github.com"})), f"no address like {address}")


def reload_profile(box: Box) -> None:
    home = box.folder / "home"
    fish = home / ".config" / "fish"
    fish.mkdir(parents=True)
    for name in (".bashrc", ".zshrc"):
        (home / name).write_text("HUB_SMOKE=reloaded\n", encoding="utf-8", newline="\n")
    (fish / "config.fish").write_text("set -g HUB_SMOKE reloaded\n", encoding="utf-8", newline="\n")
    profile = box.folder / "profile.ps1"
    profile.write_text("$HUB_SMOKE = 'reloaded'\n", encoding="utf-8")
    before = ""
    if box.shell == "pwsh":
        before = f"$PROFILE = '{profile}'"
    else:
        box.env.update(HOME=str(home))
    after = "echo $HUB_SMOKE" if box.shell != "pwsh" else "Write-Output $HUB_SMOKE"
    expect("reloaded" in box.run({}, before, after), "the profile was not read in this shell")


@contextlib.contextmanager
def container() -> Iterator[None]:
    """A fresh container that prints `started`, then `later` once /tmp/go is there."""
    system = answers("docker", "info", "--format", "{{.OSType}}")
    if system is None:
        raise Skip("no docker daemon here")
    if system != "linux":
        raise Skip("this docker runs Windows containers")
    loop = "echo started; while [ ! -e /tmp/go ]; do sleep 0.2; done; echo later; sleep 600"
    if not answers("docker", "run", "-d", "--name", CONTAINER, IMAGE, "sh", "-c", loop):
        raise Skip(f"docker could not start {IMAGE}")
    try:
        yield
    finally:
        subprocess.run(["docker", "rm", "-f", CONTAINER], capture_output=True)


def docker_ps(box: Box) -> None:
    if answers("docker", "info", "--format", "{{.OSType}}") == "windows":
        seen, listed = box.run({}), True  # no container there, but the table still has its header
    else:
        with container():
            seen = box.run({})
            listed = CONTAINER in seen
    expect(re.search(r"NAMES\s+STATUS\s+PORTS", seen) and listed, f"not the table asked for\n{seen}")


def docker_logs(box: Box) -> None:
    with container():
        box.follow({"container": CONTAINER}, "started",
                   lambda: subprocess.run(["docker", "exec", CONTAINER, "touch", "/tmp/go"], check=True), "later")


def docker_shell(box: Box) -> None:
    if sys.platform == "win32":
        raise Skip("no pseudo-terminal from Python on Windows")
    import pty

    with container():
        ours, theirs = pty.openpty()
        process = box.start({"container": CONTAINER}, stdin=theirs, stdout=theirs, stderr=theirs)
        os.close(theirs)
        timer = threading.Timer(60, stop_tree, [process])
        timer.start()
        seen = b""
        try:
            os.write(ours, b"echo in-$((40+2)); exit\n")
            while chunk := os.read(ours, 1024):
                seen += chunk
        except OSError:  # Linux ends a pseudo-terminal this way
            pass
        finally:
            process.wait(timeout=70)
            timer.cancel()
            os.close(ours)
    expect(b"in-42" in seen and process.returncode == 0, f"rc={process.returncode}\n{seen.decode(errors='replace')}")


def kubectl_context(box: Box) -> None:
    if not shutil.which("kubectl"):
        raise Skip("no kubectl here")
    config = box.folder / "config"
    config.write_text("apiVersion: v1\nkind: Config\ncurrent-context: hub-context\n", encoding="utf-8")
    box.env.update(KUBECONFIG=str(config))
    expect("hub-context" in box.run({}), "the context is not shown")


def cluster_pod() -> str:
    if answers("kubectl", "config", "current-context") != CLUSTER:
        raise Skip(f"no {CLUSTER} cluster here")
    pod = answers("kubectl", "get", "pods", "-n", "kube-system", "-l", "component=etcd", "-o", "name")
    expect(pod, "the cluster has no etcd pod")
    return str(pod).removeprefix("pod/")


def kubectl_pods(box: Box) -> None:
    pod = cluster_pod()
    expect(pod in box.run({}), "the pod is not listed")


def kubectl_logs(box: Box) -> None:
    box.follow({"pod": cluster_pod(), "namespace": "kube-system"}, "{", lambda: None, "etcd")


def wsl_list(box: Box) -> None:
    if sys.platform != "win32":
        raise Skip("wsl is only on Windows")
    box.env["WSL_UTF8"] = "1"  # wsl writes UTF-16 to a pipe otherwise; a console shows both
    names = (answers("wsl", "--list", "--quiet") or "").replace("\0", "").split()
    if not names:
        raise Skip("no WSL distribution here")
    seen = box.run({}).replace("\0", "")
    expect("VERSION" in seen and names[0] in seen, f"{names[0]} is not listed\n{seen}")


CASES: dict[str, Callable[[Box], None]] = {
    "kill-pid": kill_pid,
    "kill-name": kill_name,
    "tail-follow": tail_follow,
    "port-listen": port_listen,
    "download": download,
    "http-headers": http_headers,
    "dns-lookup": dns_lookup,
    "reload-profile": reload_profile,
    "docker-ps": docker_ps,
    "docker-logs": docker_logs,
    "docker-shell": docker_shell,
    "kubectl-context": kubectl_context,
    "kubectl-pods": kubectl_pods,
    "kubectl-logs": kubectl_logs,
    "wsl-list": wsl_list,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", type=Path)
    parser.add_argument("--only", nargs="+", choices=sorted(CASES), default=list(CASES))
    args = parser.parse_args()
    import shell_hub

    recipes = {r.id: r for r in load(Path(shell_hub.__file__).parent / "seeds")}
    rows = []
    for recipe_id in args.only:
        for runner, (shell, _, _) in runners().items():
            if recipes[recipe_id].variant_for(shell) is None:
                continue
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                box = Box(recipes[recipe_id], runner, Path(tmp))
                state, why = "ok", ""
                try:
                    CASES[recipe_id](box)
                except Skip as exc:
                    state, why = "skip", str(exc)
                except AssertionError as exc:
                    state, why = "FAIL", str(exc)
            rows.append({"id": recipe_id, "runner": runner, "shell": shell, "state": state, "why": why,
                         "command": box.command})
            text = why if state == "skip" else box.command
            print(f"{state:<4} {runner:<10} {recipe_id:<16} {text}", flush=True)
            if state == "FAIL":
                print("     " + why.replace("\n", "\n     "), flush=True)
    count = {state: sum(r["state"] == state for r in rows) for state in ("ok", "FAIL", "skip")}
    print(f"\n{count['ok']} worked, {count['FAIL']} failed, {count['skip']} skipped on {sys.platform}")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 1 if count["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
