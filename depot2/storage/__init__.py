"""Persistence contracts and implementations; domain code accesses these through State."""

from .repository import DATABASE, Repository, depot_text, managed, portrait_version
from .sqlite import SQLiteRepository

__all__ = ["DATABASE", "Repository", "SQLiteRepository", "depot_text", "managed", "portrait_version"]
