"""SYMI 双向同步 — Home Assistant 自定义集成.

Top-level stays free of Home Assistant imports so `engine.py` helpers can be
unit-tested without HA installed.
"""
from __future__ import annotations

import logging
from typing import Any

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: Any, config: dict[str, Any]) -> bool:
    from . import runtime

    return await runtime.async_setup(hass, config)


async def async_setup_entry(hass: Any, entry: Any) -> bool:
    from . import runtime

    return await runtime.async_setup_entry(hass, entry)


async def async_unload_entry(hass: Any, entry: Any) -> bool:
    from . import runtime

    return await runtime.async_unload_entry(hass, entry)
