"""What the hub tells the user instead of a traceback. Apart from store.py, which needs PyYAML."""


class StoreError(Exception):
    """A recipe file that cannot be read, a session that does not answer: a problem to tell, not a bug."""
