# A PowerShell session that outlives its window (lot G, G9)

2026-12-28. The code is in `prototypes/durable_session/`, outside the package: nothing of it ships with `hub`.

**It can be done, in Python, with the standard library alone.** A PowerShell 5.1, PowerShell 7, Git Bash or WSL session
keeps its variables, its folder, its screen and the command it is running while its window is closed, and is found
again from another window. Seen on Windows Server 2022 (build 20348) and 2025 (26100), and on a Windows 11 PC (26300)
with Windows Terminal. Gate G2 still asks for a week of use.

```
python prototypes/durable_session/durable.py open work     # opens "work", starts it if needed
python prototypes/durable_session/durable.py list
python prototypes/durable_session/durable.py close work
```

Closing the window leaves the session running, and so does F12.

## How it works

- **One process per session, without a window, holds the ConPTY.** ConPTY ends its shell when its owner ends, so the
  owner must not be the window. One holder per session rather than one service for all: a holder that dies takes one
  session with it.
- **It is started out of reach of the window.** Some terminals keep their programs in a job that is killed with them.
  The holder leaves that job, and when it cannot, WMI starts it instead. Jobs nest: leaving the inner one succeeds
  while an outer one still holds the process, so this is checked. The PC showed it, under a virtual environment, whose
  `python.exe` is a launcher with a job of its own: the session died 4 times out of 4, and lived 4 out of 4 once this
  was corrected.
- **A window is a small client** on a named pipe. Each side proves to the other that it knows a key, kept in a file of
  `%LOCALAPPDATA%` that only the user, the administrators and the system can read.
- **Reopening replays the last 256 to 512 KB drawn**, without the questions a console asks its window: their answers
  would be typed in the shell. While no window is open, the holder answers them.

## What was tried

`test_durable.py` runs on both servers, with PowerShell 5.1 and 7, when the prototype changes (workflow
`prototype-durable-session`): the window closed as a terminal closes a tab, or by the X of a real console window; a
window that kills all it started; a command that goes on meanwhile; Ctrl+C after reopening; vim; accents and emoji; a
window of another size; a second window taking the session from a frozen one; 8,000 long lines of output; a wrong key;
a holder that is killed.

`measure.py`, on GitHub's machines:

| | Server 2022, alone | in a session | Server 2025, alone | in a session |
|---|---|---|---|---|
| From a letter typed to the letter drawn, median | 12.7 ms | 12.6 ms | 12.6 ms | 12.2 ms |
| 100,000 lines of 80 letters | 5.99 s | 7.18 s | 1.35 s | 1.57 s |
| Memory of the holder | | 22 MB | | 24 MB |

On the PC, with PowerShell 5.1, a letter took about 2 ms more in a session, in both of two runs (24 to 30 ms in all).
The long output took 18.3 s alone and 31.2 s in a session in one run, 12.5 s and 10.4 s in the other, with the processor
over 70% busy with other work: that says nothing either way.

The line editor of PowerShell 5.1 loses some of the « € » and emoji sent to it as plain characters: 8 to 10 of 15
without any session, 0 to 15 of 15 in one. PowerShell 7 lost none. It is not the session's doing.

## Limits

- **A restart, a sign-out or the death of the holder ends the session.** Its programs cannot be brought back. H10 can
  only reopen the folder and the environment, as its title says.
- **The environment is that of the first window.** A session opened in Windows Terminal and reopened in Wave still has
  the variables of Windows Terminal.
- **One window at a time.** Opening a session elsewhere takes it from the window that had it.
- **A window of another size** shows its old lines cut for the old width. If the prompt itself is wider than the new
  window, the line being typed is drawn wrong too; what it does, and the next line, are right.
- **Not tried:** Wave (not found on the PC), VS Code, sleep, days of use.
- **Any program of the same user can read the key,** hence type in the session. That is no more than it can already do,
  but H2 must say so.

## What it means for what follows

- **Language (G10): Python is enough.** Typing shows almost no added delay, and a long output takes 7 to 21% longer
  on GitHub's machines, which matters only for tens of thousands of lines. The hub stays one language and one install. Rust or Go would become worth it if that is felt in use, or if the kernel has to draw
  screens itself, for instance to show one session in two windows of different sizes.
- **J3 can start from this code.** H1 becomes a holder per session and a folder that lists them, rather than one
  service; then H4 (start with Windows) has nothing left to start.
- **Two free tools now cover part of this ground**: [Zellij](https://zellij.dev/news/remote-sessions-windows-cli/) runs
  natively on Windows since 0.44 (March 2026), and [psmux](https://docs.rs/crate/psmux/3.3.6/source/README.md) is a
  tmux for Windows. They were read about, not tried. Both bring panes and keys of their own. The kernel is worth
  writing for what they do not know: each command with its exit code, and the project it serves.
- **Wave does not do it**: its [durable sessions](https://docs.waveterm.dev/durable-sessions) are for SSH only, and
  local and WSL terminals are excluded. Microsoft
  [says it is working on](https://devblogs.microsoft.com/commandline/?p=11688) bringing sessions back in its
  Intelligent Terminal, without saying whether programs would go on running. If that ships, weigh this part of J3 again.
