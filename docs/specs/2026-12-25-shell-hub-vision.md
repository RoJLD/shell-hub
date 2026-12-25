# shell-hub: thesis, vision and milestones

Status: proposed. Written on 2026-12-25, after the first prototype (`hub` 0.1). It frames the work before any new
feature: the thesis the project rests on, what would prove it wrong, where it goes and by which milestones.

## 1. Goal

**Thesis.** The problem is not the terminal. It is that a person's commands and sessions are scattered across
shells: the same intent is written three ways (bash, PowerShell, cmd), favourites live in one shell's history, and
nothing shows every session (local, WSL, SSH, containers, agents) beside the work it serves. A hub that links them
to the Brain saves more than one more terminal would. In the owner's words: « Le problème n'est pas le terminal,
mais l'éparpillement des commandes et des sessions entre les shells. Un hub qui les relie au Brain fait gagner plus
qu'un terminal de plus. »

**What would prove it wrong.** After one month of real use, the picker is called less than once a day on average
(`hub stats`). The command memory would then be worth no more than a notes file, and the project stops at G1.

**Vision.** By the end of 2027, one cockpit answers « what is running, where, and for which lot » for every session
of the owner's Windows machine and of one server. In 2028 it opens to more machines and to other users of the Brain.

**For whom.** The owner alone until J4. Other users come with J5.

**What the hub never does.**

- It never draws characters: Wave Terminal, Windows Terminal or any other emulator stays the window.
- It never invents a shell language: bash, PowerShell and Nushell stay what they are.
- It never replaces tmux on a server: it attaches to it.
- It never runs a command by itself: it places the command on the line, and a person presses Enter.

## 2. Design

Four pillars, built in this order.

1. **A command memory.** A recipe is an intent with its spelling per shell, its parameters and its tags, kept as
   YAML in git. A fuzzy search finds it from any shell. A model may propose a spelling for another shell; a person
   confirms it, and it stays unverified until someone has seen it work. Shipped as `hub` 0.1.
2. **A session kernel.** A local service owns the sessions, so they outlive the window. Each session knows its
   shell, machine, folder, project, last command and exit code. On Windows this means ConPTY; on a server the
   kernel attaches to tmux or Zellij.
3. **One interface, three forms.** The Ctrl+G picker in any shell, a panel in the Brain's cockpit, and a widget in
   Wave Terminal.
4. **Agents as users.** The cockpit shows the sessions of coding agents with their state. An agent asks for a
   session through an API or an MCP server instead of starting an invisible one. A session is linked to a lot of the
   Brain and to its pending decisions.

The code lives in the public repo `shell-hub`. A person's own recipes, their history and their usage log stay
outside it, in a private store (`~/.hub`).

## 3. Milestones

Each milestone starts only when the gate before it holds. The dates are estimates for work done beside the Brain,
not commitments.

| Milestone | Period | Gate that opens the next |
|---|---|---|
| J1 Command memory | 2026-12-25 to 2027-01-31 | G1: over 30 days, at least one pick a day on average and 20 recipes added. Otherwise the project stops. |
| J2 Wave and Brain | February and March 2027 | G2: a one-week ConPTY prototype keeps a PowerShell session alive, window closed then reopened. |
| J3 Session kernel | April to June 2027 | G3: two weeks of daily use without a lost session. |
| J4 Cockpit and agents | July to December 2027 | G4: the cockpit shows every session of the Windows machine and of one server, with its lot. |
| J5 Opening | 2028 | None: it is the target. |

The items of each milestone are in the work layer (`notes/graph/nodes/work.yaml`); the board and the roadmap are
generated from it (`notes/kanban_graph.md`, `notes/roadmap_graph.md`).

## 4. Open questions

1. Does the hub become a brick of the Brain's hub at J4, or does it stay a separate tool that the cockpit reads?
2. Is the session kernel written in Rust, in Go, or in Python first? G2's prototype should answer it.
3. Which server is the « one server » of G4?
