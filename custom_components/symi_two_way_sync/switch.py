"""Proxy switches for sync members — HA-native switch platform.

Each member entity gets a Switch that:
- mirrors the member's on/off state (visible in the device UI)
- turn_on / turn_off / toggle calls ``homeassistant.turn_on`` / ``turn_off``
  on the real entity so sync can be verified with normal switch controls
"""
from __future__ import annotations

import logging

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.loader import async_get_integration

from .const import CONF_ENTITIES, CONF_NAME, DOMAIN

_LOGGER = logging.getLogger(__name__)

_ON_STATES = frozenset(
    {"on", "open", "opening", "playing", "home", "unlocked", "heat", "cool", "auto", "dry", "fan_only"}
)
_OFF_STATES = frozenset({"off", "closed", "closing", "idle", "locked", "standby", "paused"})


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    raw = {**entry.data, **entry.options}
    entities: list[str] = list(raw.get(CONF_ENTITIES) or [])
    name = str(raw.get(CONF_NAME) or entry.title)

    sw_version = "1.0.4"
    try:
        integration = await async_get_integration(hass, DOMAIN)
        if integration.version is not None:
            sw_version = integration.version.string
    except Exception:  # noqa: BLE001
        pass

    device_info = DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=name,
        manufacturer="SYMI",
        model="双向同步",
        sw_version=sw_version,
    )

    async_add_entities(
        [
            SymiMemberSwitch(
                entry=entry,
                device_info=device_info,
                target_entity_id=eid,
                index=i,
                label=_label_for(hass, eid),
            )
            for i, eid in enumerate(entities)
        ]
    )


def _label_for(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    if state is not None:
        friendly = state.attributes.get("friendly_name")
        if friendly:
            return str(friendly)
    return entity_id


def _state_is_on(state: State | None) -> bool | None:
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    if state.state in _ON_STATES:
        return True
    if state.state in _OFF_STATES:
        return False
    return state.state == STATE_ON


class SymiMemberSwitch(SwitchEntity):
    """Switch proxy for one synced member entity."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        target_entity_id: str,
        index: int,
        label: str,
    ) -> None:
        self._target_entity_id = target_entity_id
        self._attr_unique_id = f"{entry.entry_id}_member_{index}"
        self._attr_device_info = device_info
        self._attr_name = label
        self._attr_is_on = False
        self._attr_available = True

    async def async_added_to_hass(self) -> None:
        label = _label_for(self.hass, self._target_entity_id)
        if self._attr_name != label:
            self._attr_name = label
        self._sync_from_state(self.hass.states.get(self._target_entity_id))
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self._target_entity_id], self._on_target_changed
            )
        )
        self.async_write_ha_state()

    @callback
    def _on_target_changed(self, event) -> None:
        self._sync_from_state(event.data.get("new_state"))
        self.async_write_ha_state()

    def _sync_from_state(self, state: State | None) -> None:
        on = _state_is_on(state)
        if on is None:
            self._attr_available = False
            return
        self._attr_available = True
        self._attr_is_on = on

    async def async_turn_on(self, **kwargs) -> None:
        await self.hass.services.async_call(
            "homeassistant",
            "turn_on",
            {"entity_id": self._target_entity_id},
            blocking=True,
        )
        _LOGGER.info("测试开关: 打开 %s", self._target_entity_id)

    async def async_turn_off(self, **kwargs) -> None:
        await self.hass.services.async_call(
            "homeassistant",
            "turn_off",
            {"entity_id": self._target_entity_id},
            blocking=True,
        )
        _LOGGER.info("测试开关: 关闭 %s", self._target_entity_id)
