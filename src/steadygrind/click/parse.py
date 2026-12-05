"""Zwift Click button frames.

The official Click notifies on its async characteristic after a ``RideOn``
write. Button frames are message type ``0x37`` plus a tiny protobuf: field 1
is **+**, field 2 is **−**, and ``0`` means pressed. Other message types
(idle, battery) are ignored.
"""

from __future__ import annotations

from dataclasses import dataclass

# Zwift custom GATT service shared by Click / Play / Ride.
ZWIFT_SERVICE_UUID = "00000001-19ca-4651-86e5-fa29dcdd09d1"
# Async notify: button snapshots.
ZWIFT_ASYNC_UUID = "00000002-19ca-4651-86e5-fa29dcdd09d1"
# Sync RX write: handshake.
ZWIFT_SYNC_RX_UUID = "00000003-19ca-4651-86e5-fa29dcdd09d1"

RIDE_ON = b"RideOn"
CLICK_BUTTON_MESSAGE = 0x37


@dataclass(frozen=True)
class ClickButtons:
    """One button snapshot. True means that button is held down."""

    plus_pressed: bool
    minus_pressed: bool


def is_zwift_click_name(name: str | None) -> bool:
    """True for an official Zwift Click advertisement name."""
    folded = "".join(ch for ch in (name or "").lower() if not ch.isspace())
    return bool(folded) and (
        folded == "zwiftclick" or folded.startswith("zwiftclick")
    )


def parse_click_buttons(data: bytes | bytearray) -> ClickButtons | None:
    """Return the button snapshot for a ``0x37`` frame, else None.

    A missing button field counts as released. ``0`` is pressed, anything
    else is released.
    """
    if not data or data[0] != CLICK_BUTTON_MESSAGE:
        return None
    fields = _parse_varint_fields(bytes(data[1:]))
    return ClickButtons(
        plus_pressed=fields.get(1, 1) == 0,
        minus_pressed=fields.get(2, 1) == 0,
    )


def _read_varint(buf: bytes, index: int) -> tuple[int | None, int]:
    result = 0
    shift = 0
    while index < len(buf) and shift <= 63:
        byte = buf[index]
        result |= (byte & 0x7F) << shift
        index += 1
        if not (byte & 0x80):
            return result, index
        shift += 7
    return None, index


def _parse_varint_fields(buf: bytes) -> dict[int, int]:
    """Flat protobuf of varint fields. Length-delimited and fixed fields are skipped."""
    out: dict[int, int] = {}
    index = 0
    while index < len(buf):
        key, index = _read_varint(buf, index)
        if key is None:
            break
        field, wire = key >> 3, key & 0x07
        if wire == 0:
            value, index = _read_varint(buf, index)
            if value is None:
                break
            out[field] = value
        elif wire == 2:
            length, index = _read_varint(buf, index)
            if length is None:
                break
            index += length
        elif wire == 5:
            index += 4
        elif wire == 1:
            index += 8
        else:
            break
    return out
