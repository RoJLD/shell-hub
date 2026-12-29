"""Throwaway: how often do marks overtake the text, on a loaded machine?"""
import os, subprocess, sys, tempfile, time
from pathlib import Path
from session_terminal import Terminal
from shell_hub.sessions.outputs import Outputs
HUB = [sys.executable, "-m", "shell_hub.cli", "sessions"]
for load in (0, 4, 8):
    burn = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(load)]
    for pause in ("50", "150"):
        os.environ["HUB_SESSION_PAUSE"] = pause
        folder = Path(tempfile.mkdtemp()); os.environ["HUB_SESSIONS"] = str(folder)
        w = Terminal([*HUB, "open", "work", "--shell", os.environ["TEST_SHELL"]]); w.wait_for("PS ", 90); w.settle()
        path = folder / "records" / "outputs.db"; n = 60; t = time.time()
        for i in range(n):
            w.type(f"cmd /c 'echo a{i}& echo b{i}'\r")
            end = time.time() + 30
            while time.time() < end:
                if path.exists():
                    o = Outputs(path); got = [d for d in o.find(limit=999) if d.ended]; o.close()
                    if len(got) > i: break
                time.sleep(.02)
        time.sleep(1); o = Outputs(path); kept = [o.lines(d.id) for d in reversed(o.find(limit=999))]; o.close()
        bad = [(i, k) for i, k in enumerate(kept) if k != [f"a{i}", f"b{i}"]]
        print("RESULT load", load, "pause", pause, "bad", len(bad), "of", len(kept), "seconds", round(time.time() - t), bad[:6], flush=True)
        w.close(); subprocess.run([*HUB, "close", "work"], timeout=60)
    for b in burn: b.kill()
