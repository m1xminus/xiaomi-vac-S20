"""Harness tests: suction levels on the vacuum entity and in area cleaning."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.vacuum import VacuumEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from custom_components.xiaomi_vac.vacuum import XiaomiVacuum

_SPEEDS = {"silent": 0, "standard": 1, "medium": 2, "turbo": 3}


def _make_vacuum(hass: HomeAssistant, fan_speeds: dict | None = _SPEEDS) -> XiaomiVacuum:
    coordinator = MagicMock()
    coordinator.device.core.fan_speeds = fan_speeds
    coordinator.data = SimpleNamespace(fan_speed_raw=1)
    coordinator.async_request_refresh = AsyncMock()
    entry = MagicMock()
    entry.data = {}
    vac = XiaomiVacuum(coordinator, entry)
    vac.hass = hass
    return vac


async def test_fan_speed_exposed(hass: HomeAssistant) -> None:
    vac = _make_vacuum(hass)
    assert vac.supported_features & VacuumEntityFeature.FAN_SPEED
    assert vac.fan_speed_list == ["silent", "standard", "medium", "turbo"]
    assert vac.fan_speed == "standard"
    vac.coordinator.data.fan_speed_raw = None
    assert vac.fan_speed is None


async def test_fan_speed_absent_without_value_table(hass: HomeAssistant) -> None:
    vac = _make_vacuum(hass, fan_speeds=None)
    assert not vac.supported_features & VacuumEntityFeature.FAN_SPEED


async def test_set_fan_speed(hass: HomeAssistant) -> None:
    vac = _make_vacuum(hass)
    await vac.async_set_fan_speed("turbo")
    vac._device.set_fan_speed.assert_called_once_with("turbo")
    with pytest.raises(ServiceValidationError):
        await vac.async_set_fan_speed("warp")


@pytest.mark.parametrize(
    ("picked", "expected"),
    [(None, {"room_id": 12}), ("silent", {"room_id": 12, "wind_power": 0}),
     ("turbo", {"room_id": 12, "wind_power": 3})],
)
async def test_area_cleaning_uses_picked_speed(
    hass: HomeAssistant, picked: str | None, expected: dict
) -> None:
    vac = _make_vacuum(hass)
    if picked:
        await vac.async_set_fan_speed(picked)
    with (
        patch.object(vac, "async_apply_room_preferences", AsyncMock()) as apply,
        patch.object(vac, "async_clean_segment", AsyncMock()) as clean,
        patch("custom_components.xiaomi_vac.vacuum.asyncio.sleep", AsyncMock()),
    ):
        await vac.async_clean_segments(["12"])
    apply.assert_awaited_once_with([expected])
    clean.assert_awaited_once_with([12])
