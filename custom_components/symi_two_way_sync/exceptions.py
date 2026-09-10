"""Exceptions for SYMI 双向同步."""
from __future__ import annotations


class SymiSyncError(Exception):
    """Base error."""


class EntityUnavailableError(SymiSyncError):
    """Entity is missing or unavailable."""


class ApplyFailedError(SymiSyncError):
    """Apply failed after retries."""
