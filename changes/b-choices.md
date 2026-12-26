- A parameter of a recipe can list the only values it takes, `choices: [debug, info]`, or name a command whose lines
  are offered as values, `choices_from: "git branch --format=%(refname:short)"`. That command is started without a
  shell, and the one of a team recipe only if `HUB_TEAM_COMMANDS=1`. `hub check` reports a wrong description.
