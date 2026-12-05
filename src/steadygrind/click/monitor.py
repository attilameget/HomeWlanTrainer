"""Zwift Click link: Bluetooth on macOS/Windows, no-op elsewhere."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from steadygrind.click.parse import (
    RIDE_ON,
    ZWIFT_ASYNC_UUID,
    ZWIFT_SYNC_RX_UUID,
    ClickButtons,
    is_zwift_click_name,
    parse_click_buttons,
)

logger = logging.getLogger(__name__)

CONNECT_TIMEOUT_S = 12.0

PressHandler = Callable[[str], Awaitable[None]]


class ClickDevice:
    def __init__(self, device_id: str, name: str) -> None:
        self.device_id = device_id
        self.name = name


class ClickLink:
    """Discover, connect, and report + / − presses. `supported` is False without BLE."""

    supported: bool = False

    @property
    def connected(self) -> bool:
        return False

    @property
    def device_id(self) -> str | None:
        return None

    @property
    def device_name(self) -> str | None:
        return None

    def set_press_handler(self, handler: PressHandler | None) -> None:
        return None

    async def discover(self, timeout_s: float = 8.0) -> list[ClickDevice]:
        raise RuntimeError("Zwift Click is only available on macOS and Windows")

    async def connect(self, device_id: str, name: str | None = None) -> None:
        raise RuntimeError("Zwift Click is only available on macOS and Windows")

    async def disconnect(self) -> None:
        return None


class NullClick(ClickLink):
    """Host without BLE. Routes answer 404."""


class BleZwiftClick(ClickLink):
    """Official Zwift Click via bleak (CoreBluetooth / WinRT).

    macOS exposes a UUID, not a MAC address. Windows may expose a MAC-style
    address. Settings stores whatever id bleak returns.

    The first ``0x37`` frame after connect is a baseline snapshot and does
    not change intensity. Later edges (released → pressed) are presses.
    """

    supported = True

    def __init__(self) -> None:
        self._client: Any = None
        self._connected = False
        self._device_id: str | None = None
        self._device_name: str | None = None
        self._on_press: PressHandler | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._have_baseline = False
        self._plus = False
        self._minus = False

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def device_id(self) -> str | None:
        return self._device_id

    @property
    def device_name(self) -> str | None:
        return self._device_name

    def set_press_handler(self, handler: PressHandler | None) -> None:
        self._on_press = handler

    def apply_notification(self, data: bytes | bytearray) -> list[str]:
        """Return new presses (``plus`` / ``minus``) for one notification.

        The first button frame only records where the buttons already are.
        """
        snap = parse_click_buttons(data)
        if snap is None:
            return []
        if not self._have_baseline:
            self._remember(snap)
            self._have_baseline = True
            return []
        presses: list[str] = []
        if snap.plus_pressed and not self._plus:
            presses.append("plus")
        if snap.minus_pressed and not self._minus:
            presses.append("minus")
        self._remember(snap)
        return presses

    def _remember(self, snap: ClickButtons) -> None:
        self._plus = snap.plus_pressed
        self._minus = snap.minus_pressed

    def _reset_buttons(self) -> None:
        self._have_baseline = False
        self._plus = False
        self._minus = False

    def _on_async(self, _sender: Any, data: bytearray) -> None:
        presses = self.apply_notification(data)
        handler = self._on_press
        loop = self._loop
        if not presses or handler is None or loop is None:
            return
        for which in presses:
            loop.call_soon_threadsafe(self._schedule_press, which)

    def _schedule_press(self, which: str) -> None:
        handler = self._on_press
        if handler is None:
            return
        asyncio.create_task(handler(which), name=f"click-{which}")

    def _on_ble_disconnect(self, *_args: Any) -> None:
        self._connected = False
        self._reset_buttons()

    async def discover(self, timeout_s: float = 8.0) -> list[ClickDevice]:
        BleakScanner = _import_scanner()
        found = await BleakScanner.discover(timeout=max(1.0, float(timeout_s)))
        devices: list[ClickDevice] = []
        seen: set[str] = set()
        for dev in found:
            addr = getattr(dev, "address", None)
            name = getattr(dev, "name", None)
            if not addr or addr in seen or not is_zwift_click_name(name):
                continue
            seen.add(addr)
            devices.append(ClickDevice(device_id=str(addr), name=str(name)))
        return devices

    async def connect(self, device_id: str, name: str | None = None) -> None:
        device_id = (device_id or "").strip()
        if not device_id:
            raise ValueError("Zwift Click device id is required")
        if (
            self._connected
            and self._device_id == device_id
            and self._client is not None
        ):
            if name:
                self._device_name = name
            return

        await self.disconnect()
        BleakClient = _import_client()
        self._loop = asyncio.get_running_loop()
        client = BleakClient(device_id, disconnected_callback=self._on_ble_disconnect)
        try:
            await asyncio.wait_for(client.connect(), timeout=CONNECT_TIMEOUT_S)
            await asyncio.wait_for(
                client.start_notify(ZWIFT_ASYNC_UUID, self._on_async),
                timeout=CONNECT_TIMEOUT_S,
            )
            await asyncio.wait_for(
                client.write_gatt_char(ZWIFT_SYNC_RX_UUID, RIDE_ON, response=True),
                timeout=CONNECT_TIMEOUT_S,
            )
        except Exception:
            try:
                await client.disconnect()
            except Exception:  # noqa: BLE001
                pass
            self._on_ble_disconnect()
            raise

        self._client = client
        self._device_id = device_id
        self._device_name = name or self._device_name or "Zwift Click"
        self._connected = True
        self._reset_buttons()
        logger.info("Zwift Click connected to %s (%s)", self._device_name, device_id)

    async def disconnect(self) -> None:
        client = self._client
        self._client = None
        self._connected = False
        self._reset_buttons()
        if client is None:
            return
        try:
            await client.stop_notify(ZWIFT_ASYNC_UUID)
        except Exception:  # noqa: BLE001
            pass
        try:
            await client.disconnect()
        except Exception:  # noqa: BLE001
            pass
        logger.info("Zwift Click disconnected")


def _import_scanner() -> Any:
    try:
        from bleak import BleakScanner
    except ImportError as exc:
        raise RuntimeError(
            "Zwift Click needs the bleak package (macOS/Windows build)"
        ) from exc
    return BleakScanner


def _import_client() -> Any:
    try:
        from bleak import BleakClient
    except ImportError as exc:
        raise RuntimeError(
            "Zwift Click needs the bleak package (macOS/Windows build)"
        ) from exc
    return BleakClient
