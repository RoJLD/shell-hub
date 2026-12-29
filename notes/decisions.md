# Decisions (ADR log)

Append-only: one dated entry per decision, never rewritten; a reversal is a new entry titled
`REVERSAL: <original title>`. `research_graph sync --write` gives each `## YYYY-MM-DD — Title` heading an ADR node
(`adr-<date>-<slug>`), and `research_graph check` fails while a heading has no node or an empty body.

## 2026-12-25 — Keep the work state in this graph

**Context.** The first prototype was written before the project had a thesis, milestones or items; the owner asked
for the framing to come first and to live in the Brain's format.

**Decision.** The spec, the milestones and the work items live in `notes/graph`; the board and the roadmap are
generated from it (`research_graph kanban --write`) and never edited by hand.

**Why.** One source that a person and a script can both read, in the format the owner's other projects use.

**Revisit if.** The graph is no longer read before work starts.

## 2026-12-25 — Build a hub beside existing terminals, not a terminal

**Context.** Three shapes were weighed: a full terminal emulator, a block workspace built on an existing engine, and
a hub of shells. Warp opened its client in April 2026, Wave Terminal is Apache-2.0 with blocks, durable SSH and AI,
and Ghostty leads on speed: the emulator and workspace ground is taken, for free.

**Decision.** shell-hub is a hub: a command memory and a session kernel usable from any terminal. It never draws
characters.

**Why.** What none of the three offers is a command memory across shells and a view of every session linked to the
work in progress. The hub is small, different, and useful from its first week.

**Revisit if.** Warp or Wave ship a cross-shell command memory kept in git, or the picker is called less than once a
day after a month of use.

## 2026-12-25 — Wave Terminal is the window on Windows

**Context.** The owner works on Windows with PowerShell, Git Bash and WSL. Ghostty dropped its Windows roadmap for
the application (release notes of 1.4.0). Warp is the most finished but ties AI and sync to an account, and its
client is AGPL beside a proprietary service.

**Decision.** Wave Terminal is the window the hub is built beside, and the first it integrates with (J2).

**Why.** Apache-2.0, the owner's own model keys or a local model, Git Bash and WSL2 detected, and a `wsh` command
the hub can call.

**Revisit if.** Wave's weight (Electron) or its bugs make it unpleasant in daily use, or Windows Terminal gains what
the hub needs from a window.

## 2026-12-25 — Public code, private recipes

**Context.** The owner made the repo public for free CI on three systems; the code holds nothing private. A person's
recipes, history and usage log can hold host names, paths and habits.

**Decision.** The code and the seed recipes live in the public repo. The owner's own recipes, the usage log and
anything read from a history stay in a private store (`~/.hub`), never in this repo.

**Why.** Free CI on Windows is what tells whether the code holds there; a public repo must not carry a person's
commands.

**Revisit if.** The repo goes private, or the seeds and a person's recipes need one shared history.

## 2026-12-25 — The hub is for its owner alone until J4

**Context.** Opening to other users means install paths, documentation and support that slow the first milestones.

**Decision.** Until J4 is reached, the hub is built and judged on one person's daily use. Other users come with J5.

**Why.** The thesis is tested by one person's use; a second user does not make that test faster.

**Revisit if.** Another user of the Brain asks for it before J4.

## 2026-12-28 — One process per session, in Python, and no service

**Context.** J3 was cut around one local service that owns every session and starts with Windows (H1, H4). The
prototype (`notes/durable-session-prototype.md`) kept sessions alive with one windowless process each, in Python with
the standard library alone, at 22 to 24 MB per session and almost no added delay. The owner asked on 2026-12-28 to
start J3 without waiting for the week of use that gate G2 asks for; G2 is not declared reached.

**Decision.** A session is one process that holds its pseudoconsole, and one file that says how to reach it and how to
start it again. There is no service and nothing starts with Windows (H4 is dropped). The process imports the standard
library alone.

**Why.** A process that dies takes one session with it, not all. After a restart nothing could be resumed by a service
that opening the session does not do as well. An installed hub can be updated while sessions run, except the packaged
program, whose own file is in use.

**Revisit if.** The cockpit (J4) needs what only a common process can give, or typing or long outputs feel slow in
daily use.

## 2026-12-28 — The hub stays a separate tool that the Brain reads

**Context.** Question 1 of the vision, item I1: at J4, does the hub become a brick of the Brain, or stay a tool that
the Brain's cockpit reads? Three shapes were weighed: a separate tool, a separate tool that the owner's app hub
installs and updates, and code moved into the Brain's engine.

**Decision.** The hub keeps its repo and its versions. The Brain's cockpit shows the hub's sessions in a panel, through
the Brain's plugins, from data the hub gives as JSON. The hub reads the Brain's files and never writes them.

**Why.** Nothing is added to the Brain before its 1.0, and the hub can still stop at gate G1. An install by the app hub
can be added later without moving any code; the reverse, taking code out of the engine, would cost more.

**Revisit if.** The cockpit needs more than it can read from the hub, or the hub opens to other users of the Brain (J5).
