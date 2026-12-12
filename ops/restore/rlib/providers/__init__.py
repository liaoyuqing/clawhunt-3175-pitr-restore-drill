"""Provider factory: one operator interface, three interchangeable backends."""

from __future__ import annotations

from ..config import BACKENDS, Settings
from ..errors import UsageError
from .base import InstanceRef, Provider


def get_provider(settings: Settings, backend: str | None = None) -> Provider:
    name = (backend or settings.backend or "cloud").strip().lower()
    if name not in BACKENDS:
        raise UsageError("unknown backend " + repr(name) + "; expected one of " + ", ".join(BACKENDS))
    if name == "sqlite":
        from .sqlite_provider import SqliteProvider
        return SqliteProvider(settings)
    if name in ("postgres", "local"):
        from .local_pg import LocalPgProvider
        return LocalPgProvider(settings)
    from .cloud_stub import CloudStubProvider
    return CloudStubProvider(settings)


__all__ = ["get_provider", "Provider", "InstanceRef"]
