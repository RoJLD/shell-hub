# What models get wrong (lot D, D4)

2026-12-26, ollama 0.40.26 on a 4-core machine without a graphics card, Qwen2.5 7B and 3B (Q4_K_M). For each of the 26
seeds that have their own PowerShell spelling, that spelling was hidden and asked for again. The harmless proposals
were run in PowerShell 7 in the sandbox of `tests/smoke_seeds.py`; the others were judged by reading, by Claude.

| | Claude (`claude -p`) | Qwen2.5 7B | Qwen2.5 3B |
|---|---|---|---|
| Does what the recipe says | 26 | 16 | 8 |
| Wrong, and nothing in the hub stops it | 0 | 8 | 15 |
| Refused by the hub (a parameter was dropped) | 0 | 0 | 2 |
| "No equivalent", though there is one | 0 | 2 | 1 |

Claude was asked the same day through `claude -p` 2.1.293 on Windows (model `claude-opus-5-5`), with the usual settings
of that machine, so this is not the bare model. Windows PowerShell 5.1 read all 26 answers. 16 were run in
PowerShell 7 on Linux beside the known spelling, `git-clean-merged` in a throwaway repository; 10 were judged by
reading, among them `tar.exe` for an archive, since the tar of Linux does not open a .zip and that of Windows does. An
answer took 32 to 38 seconds, start of the program included, four at a time.

It is right, and not always the same as the seed: `find-text` looks for the exact text and minds its case, as grep
does and the PowerShell seed does not; `ps-list` ends with `Format-Table`, which nothing can be piped after.

`python tools/measure_model.py "<translator>" answers.json` asks the 26 questions again.

## What goes wrong with the local ones

- **It runs, and does something else.** `where {{program}}` for `which`: in PowerShell `where` is `Where-Object`, and
  prints nothing. `dir -a` for `ls -la`. The number of lines instead of the value of a variable. The exit code is 0 in
  the first and the last case.
- **Invented names.** `Get-NetTCPListener`, `-Continuous`, a property `Status-Headers`. The parser accepts them: a name
  is only looked up when the command runs.
- **Another system's tools.** `jq`, `wc -c` and `du -sh`, the last two for cmd.
- **Giving up.** With the first wording of the question, the 7B model answered NONE to 14 of 19 questions, `export` to
  PowerShell included. An example and "a longer command is fine" brought most of them back.
- **Copying the question.** Numbered lines come back numbered, and a described JSON key comes back as its description.
  An example of the answer works better than its description.

## What the hub took from it

- The question holds an example. `NONE` is kept with the name of the translator, so that a better one is asked again.
- A syntax check catches a broken command, not a wrong one: a recorded spelling stays unverified until a person ran it.
- Below 7B, the answers are not worth reading.

## Not done yet

- The `anthropic` translator, which calls the Claude API through its SDK: only the shape of its request is tested.
- Telling the person which program or cmdlet of a proposal is not found on this machine: it would have shown most of the
  invented names and foreign tools.
