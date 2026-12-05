"""Zwift Click button frames, press edges, and intensity steps."""

from __future__ import annotations

import platform
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from steadygrind.api import routes as routes_mod
from steadygrind.click import create_zwift_click
from steadygrind.click.autoconnect import ClickAutoconnect
from steadygrind.click.monitor import BleZwiftClick, ClickDevice, NullClick
from steadygrind.click.parse import is_zwift_click_name, parse_click_buttons
from steadygrind.config import Settings, apply_persisted_settings, persisted_settings
from steadygrind.engine.engine import WorkoutEngine
from steadygrind.storage.repository import Repository
from steadygrind.trainer.simulated import SimulatedTrainer


def _frame(plus: int, minus: int) -> bytes:
    """0x37 protobuf: field 1 = +, field 2 = −. 0 pressed, 1 released."""
    return bytes([0x37, 0x08, plus, 0x10, minus])


def test_parse_plus_and_minus():
    assert parse_click_buttons(_frame(0, 1)).plus_pressed is True
    assert parse_click_buttons(_frame(0, 1)).minus_pressed is False
    assert parse_click_buttons(_frame(1, 0)).plus_pressed is False
    assert parse_click_buttons(_frame(1, 0)).minus_pressed is True
    assert parse_click_buttons(_frame(1, 1)).plus_pressed is False
    released = parse_click_buttons(_frame(1, 1))
    assert released is not None
    assert released.minus_pressed is False


def test_parse_ignores_other_messages_and_empty():
    assert parse_click_buttons(b"") is None
    assert parse_click_buttons(bytes([0x15])) is None
    assert parse_click_buttons(bytes([0x19, 0x10, 80])) is None


def test_click_name_matches_official_click_only():
    assert is_zwift_click_name("Zwift Click") is True
    assert is_zwift_click_name("zwiftclick") is True
    assert is_zwift_click_name("Zwift Play") is False
    assert is_zwift_click_name("Zwift Ride") is False
    assert is_zwift_click_name("") is False
    assert is_zwift_click_name(None) is False


def test_first_frame_is_baseline_then_edges_fire_once():
    click = BleZwiftClick()
    assert click.apply_notification(_frame(0, 1)) == []
    assert click.apply_notification(_frame(0, 1)) == []
    assert click.apply_notification(_frame(1, 1)) == []
    assert click.apply_notification(_frame(0, 1)) == ["plus"]
    assert click.apply_notification(_frame(0, 1)) == []
    assert click.apply_notification(_frame(1, 0)) == ["minus"]
    assert click.apply_notification(_frame(1, 1)) == []


def test_create_zwift_click_follows_platform():
    link = create_zwift_click()
    if platform.system() in {"Darwin", "Windows"}:
        assert link.supported is True
        assert isinstance(link, BleZwiftClick)
    else:
        assert link.supported is False
        assert isinstance(link, NullClick)


class _Click(NullClick):
    supported = True

    def __init__(self) -> None:
        self._connected = False
        self._device_id: str | None = None
        self._device_name: str | None = None

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def device_id(self) -> str | None:
        return self._device_id

    @property
    def device_name(self) -> str | None:
        return self._device_name

    async def discover(self, timeout_s: float = 8.0) -> list[ClickDevice]:
        return [ClickDevice("uuid-click", "Zwift Click")]

    async def connect(self, device_id: str, name: str | None = None) -> None:
        self._connected = True
        self._device_id = device_id
        self._device_name = name or "Zwift Click"

    async def disconnect(self) -> None:
        self._connected = False


@dataclass
class _Settings:
    click_auto_connect: bool = True
    click_device_id: str | None = "uuid-click"
    click_device_name: str | None = "Zwift Click"
    ftp_w: int = 200
    incline_pct: float = 0.0
    trainer_mode: str = "simulated"
    trainer_host: str | None = None
    trainer_port: int = 36866
    allow_simulated: bool = True
    auto_connect: bool = False
    hr_device_id: str | None = None
    hr_device_name: str | None = None
    hr_auto_connect: bool = True
    discover_timeout_s: float = 1.0


def _app(click: Any, settings: _Settings | None = None) -> Any:
    settings = settings or _Settings()
    state = MagicMock()
    state.settings = settings
    state.click = click
    state.repo = MagicMock()
    state.click_autoconnect = ClickAutoconnect(get_app=lambda: state, interval_s=5)
    return state


@pytest.mark.asyncio
async def test_click_autoconnect_uses_saved_id_and_pauses():
    click = _Click()
    state = _app(click)
    svc: ClickAutoconnect = state.click_autoconnect
    assert await svc.try_connect_now() is True
    assert click.connected is True
    assert click.device_id == "uuid-click"
    svc.pause()
    await click.disconnect()
    assert await svc.try_connect_now() is False
    assert click.connected is False


@pytest.mark.asyncio
async def test_click_routes_hidden_without_ble_link():
    state = _app(NullClick())
    req = MagicMock()
    req.app.state = state
    with pytest.raises(HTTPException) as exc:
        await routes_mod.click_discover(req)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_click_connect_persists_and_disconnect_pauses():
    click = _Click()
    state = _app(click, _Settings(click_device_id=None, click_device_name=None))
    state.click_autoconnect.pause()
    req = MagicMock()
    req.app.state = state

    found = await routes_mod.click_discover(req)
    assert found["count"] == 1
    assert state.settings.click_device_id == "uuid-click"

    body = routes_mod.ClickConnectBody(device_id="uuid-click", name="Zwift Click")
    connected = await routes_mod.click_connect(req, body)
    assert connected["connected"] is True
    assert connected["already_connected"] is False
    assert state.click_autoconnect.paused is False
    state.repo.save_settings.assert_called()

    dropped = await routes_mod.click_disconnect(req)
    assert dropped["was_connected"] is True
    assert dropped["connected"] is False
    assert click.connected is False
    assert state.click_autoconnect.paused is True


@pytest.mark.asyncio
async def test_click_step_adjusts_intensity():
    trainer = SimulatedTrainer()
    engine = WorkoutEngine(trainer, incline_pct=1.5)
    state = MagicMock()
    state.engine = engine

    await routes_mod.apply_click_step(state, "plus")
    assert engine.live.intensity_pct == 105
    assert engine.live.incline_pct == 1.5
    await routes_mod.apply_click_step(state, "minus")
    assert engine.live.intensity_pct == 100
    for _ in range(12):
        await routes_mod.apply_click_step(state, "plus")
    assert engine.live.intensity_pct == 150
    await routes_mod.apply_click_step(state, "other")
    assert engine.live.intensity_pct == 150


@pytest.mark.asyncio
async def test_engine_live_reports_click_connection():
    trainer = SimulatedTrainer()
    click = _Click()
    engine = WorkoutEngine(trainer, click=click)
    assert engine.live.click_connected is False
    await click.connect("uuid-click", "Zwift Click")
    assert engine.live.click_connected is True


def test_click_settings_merge_keeps_older_keys(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "t.db")
    repo.save_settings(
        {
            "ftp_w": 250,
            "hr_device_id": "strap-1",
            "legacy_custom_flag": True,
        }
    )
    settings = Settings()
    apply_persisted_settings(settings, repo.get_settings())
    assert settings.ftp_w == 250
    assert settings.hr_device_id == "strap-1"
    assert settings.click_auto_connect is True
    assert settings.click_device_id is None
    settings.click_device_id = "click-1"
    settings.click_device_name = "Zwift Click"
    settings.click_auto_connect = False
    repo.save_settings(persisted_settings(settings))
    saved = repo.get_settings()
    assert saved["ftp_w"] == 250
    assert saved["hr_device_id"] == "strap-1"
    assert saved["legacy_custom_flag"] is True
    assert saved["click_device_id"] == "click-1"
    assert saved["click_auto_connect"] is False
    restored = Settings()
    apply_persisted_settings(restored, saved)
    assert restored.click_device_id == "click-1"
    assert restored.click_device_name == "Zwift Click"
    assert restored.click_auto_connect is False
    assert restored.ftp_w == 250
