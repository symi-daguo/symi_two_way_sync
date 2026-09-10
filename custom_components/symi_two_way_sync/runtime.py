"""HA runtime wiring (imported only when Home Assistant loads the integration)."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_DEBOUNCE_MS,
    CONF_DELAY_MS,
    CONF_DIRECTION,
    CONF_ENABLED,
    CONF_ENTITIES,
    CONF_NAME,
    DEFAULT_DEBOUNCE_MS,
    DIRECTION_TWO_WAY,
    DOMAIN,
    PLATFORMS,
)
from .engine import SymiSyncEngine

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def _entry_group(entry: ConfigEntry) -> dict[str, Any]:
    raw = {**entry.data, **entry.options}
    return {
        CONF_NAME: raw.get(CONF_NAME) or entry.title,
        CONF_ENTITIES: list(raw.get(CONF_ENTITIES) or []),
        CONF_DIRECTION: raw.get(CONF_DIRECTION, DIRECTION_TWO_WAY),
        CONF_DEBOUNCE_MS: int(raw.get(CONF_DEBOUNCE_MS, DEFAULT_DEBOUNCE_MS)),
        CONF_DELAY_MS: int(raw.get(CONF_DELAY_MS, 0)),
        CONF_ENABLED: bool(raw.get(CONF_ENABLED, True)),
    }


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})
    group = _entry_group(entry)
    engine = SymiSyncEngine(hass, group)
    await engine.async_start()

    hass.data[DOMAIN][entry.entry_id] = {"engine": engine}

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if not hass.data[DOMAIN].get("_services"):
        async def _reload_all(_call: ServiceCall) -> None:
            for eid in list(hass.data.get(DOMAIN, {})):
                if eid.startswith("_"):
                    continue
                await hass.config_entries.async_reload(eid)

        async def _describe(_call: ServiceCall) -> None:
            snaps = []
            for eid, data in hass.data.get(DOMAIN, {}).items():
                if eid.startswith("_") or not isinstance(data, dict):
                    continue
                eng = data.get("engine")
                if eng is not None:
                    snaps.append({"entry_id": eid, "snapshot": eng.describe()})
            _LOGGER.warning("symi_two_way_sync 状态: %s", snaps)
            hass.bus.async_fire(f"{DOMAIN}_describe", {"entries": snaps})

        hass.services.async_register(DOMAIN, "reload", _reload_all)
        hass.services.async_register(DOMAIN, "describe", _describe)
        hass.data[DOMAIN]["_services"] = True

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    _LOGGER.info(
        "已启用同步组「%s」: %s",
        group[CONF_NAME],
        group[CONF_ENTITIES],
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    data = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if data and (engine := data.get("engine")):
        await engine.async_stop()

    remaining = [k for k in hass.data.get(DOMAIN, {}) if not str(k).startswith("_")]
    if not remaining:
        hass.data[DOMAIN].pop("_services", None)
        for svc in ("reload", "describe"):
            if hass.services.has_service(DOMAIN, svc):
                hass.services.async_remove(DOMAIN, svc)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
