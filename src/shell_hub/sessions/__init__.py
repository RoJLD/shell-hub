"""Shell sessions that outlive their window, on Windows. See docs/sessions.md, and notes/session-kernel.md for how.

One process without a window (holder.py) holds the console of one session. A window (window.py) is a small client.
"""
