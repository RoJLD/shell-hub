- `hub mcp` lets an agent work in a session you watch, on Windows: it opens a window, runs commands there and reads what
  they wrote. For Claude Code: `claude mcp add --scope user hub -- hub mcp`. It types only in the sessions an agent
  opened, and only while a window shows them.
- `hub sessions --json` says which agent opened a session, in `agent`.
