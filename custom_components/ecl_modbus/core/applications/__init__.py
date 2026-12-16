"""Register maps, one per ECL application key."""

from __future__ import annotations

from ..registers import Application
from .p330_15 import P330_15

APPLICATIONS: dict[str, Application] = {app.key: app for app in (P330_15,)}

__all__ = ["APPLICATIONS"]
