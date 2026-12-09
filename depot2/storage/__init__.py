"""Persistence contracts and implementations; domain code accesses these through State."""

from .repository import DATABASE, Repository, managed
from .sqlite import SQLiteRepository

__all__ = ["DATABASE", "Repository", "SQLiteRepository", "managed"]
