"""Attach real member entities to the sync device (HA entity registry).

This is the Home Assistant–native way to show full device controls / more-info
dialogs on the sync device page — we do not invent proxy switches or custom UI.
On unload we restore each entity's previous device_id.
"""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import CONF_ENTITIES, CONF_NAME, DOMAIN

_LOGGER = logging.getLogger(__name__)

# hass.data[DOMAIN][entry_id]["original_devices"]: dict[entity_id, device_id|None]


async def async_setup_device_links(
    hass: HomeAssistant, entry: ConfigEntry, group: dict[str, Any]
) -> dr.DeviceEntry:
    """Create/update sync device and attach member entities to it."""
    name = str(group.get(CONF_NAME) or entry.title)
    entities: list[str] = list(group.get(CONF_ENTITIES) or [])

    integration_version = "1.0.4"
    try:
        from homeassistant.loader import async_get_integration

        integration = await async_get_integration(hass, DOMAIN)
        if integration.version is not None:
            integration_version = integration.version.string
    except Exception:  # noqa: BLE001
        pass

    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        manufacturer="SYMI",
        model="双向同步",
        name=name,
        sw_version=integration_version,
    )

    ent_reg = er.async_get(hass)
    data = hass.data.setdefault(DOMAIN, {}).setdefault(entry.entry_id, {})
    originals: dict[str, str | None] = dict(data.get("original_devices") or {})

    # Restore entities no longer in the group
    for eid in list(originals):
        if eid in entities:
            continue
        _restore_one(ent_reg, eid, originals.pop(eid, None))

    # Attach current members
    for eid in entities:
        ent = ent_reg.async_get(eid)
        if ent is None:
            _LOGGER.warning("实体不存在，无法挂到同步设备: %s", eid)
            continue
        if eid not in originals:
            # Only remember the first known original device
            originals[eid] = ent.device_id
        if ent.device_id != device.id:
            ent_reg.async_update_entity(eid, device_id=device.id)
            _LOGGER.debug("已挂载实体到同步设备: %s -> %s", eid, device.id)

    data["original_devices"] = originals
    data["device_id"] = device.id
    return device


def async_teardown_device_links(hass: HomeAssistant, entry_id: str) -> None:
    """Restore member entities to their original devices."""
    data = hass.data.get(DOMAIN, {}).get(entry_id) or {}
    originals: dict[str, str | None] = dict(data.get("original_devices") or {})
    if not originals:
        return
    ent_reg = er.async_get(hass)
    for eid, old_device_id in list(originals.items()):
        _restore_one(ent_reg, eid, old_device_id)
    data["original_devices"] = {}


def _restore_one(
    ent_reg: er.EntityRegistry, entity_id: str, old_device_id: str | None
) -> None:
    ent = ent_reg.async_get(entity_id)
    if ent is None:
        return
    try:
        ent_reg.async_update_entity(entity_id, device_id=old_device_id)
        _LOGGER.debug("已还原实体设备归属: %s -> %s", entity_id, old_device_id)
    except Exception:  # noqa: BLE001
        _LOGGER.exception("还原实体设备归属失败: %s", entity_id)
