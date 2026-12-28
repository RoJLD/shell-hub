import os, sys, time
sys.path.insert(0, "tests")
os.environ["HUB_SESSIONS"] = os.path.abspath("diag")
from session_terminal import Terminal
HUB = [sys.executable, "-m", "shell_hub.cli", "sessions"]
S = os.environ["TEST_SHELL"]
for name, what in {"a": ["--shell", S], "b": ["--", S, "-NoLogo", "-NoExit", "-Command", "1"],
                   "c": ["--", S, "-NoLogo", "-NoProfile"]}.items():
    f = Terminal([*HUB, "open", name, *what], cols=100, rows=30)
    f.wait_for("PS "); f.type("cd C:\\; 1..50 | % { \"line $_ \" + 'x' * 70 }\r"); f.wait_for("line 50"); f.settle(); f.close()
    g = Terminal([*HUB, "open", name], cols=70, rows=20)
    g.wait_for("line 50"); g.settle()
    n = len(g.raw)
    print("=====", name, "tail of replay:", g.raw[-2500:].replace(b"x" * 20, b"X"))
    g.type("'one ' + 'two'\r"); g.settle()
    print("--- typed:", g.raw[n:].replace(b"x" * 20, b"X")); print(g.text().replace("x" * 20, "X"), flush=True)
    g.close()
