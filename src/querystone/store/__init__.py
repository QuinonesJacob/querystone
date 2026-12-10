"""Database persistence (ADR 0016). Services import `Store` from here."""

from querystone.store.store import Store

__all__ = ["Store"]
