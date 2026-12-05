"""Zwift Click link. Bluetooth via bleak on macOS and Windows."""

from __future__ import annotations

import platform

from steadygrind.click.monitor import BleZwiftClick, ClickDevice, ClickLink, NullClick

__all__ = [
    "BleZwiftClick",
    "ClickDevice",
    "ClickLink",
    "NullClick",
    "create_zwift_click",
]


def create_zwift_click() -> ClickLink:
    """Bleak on Darwin/Windows; a no-op link elsewhere."""
    if platform.system() in {"Darwin", "Windows"}:
        return BleZwiftClick()
    return NullClick()
