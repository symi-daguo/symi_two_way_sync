"""Constants for SYMI 双向同步."""
from __future__ import annotations

from typing import Final

DOMAIN: Final = "symi_two_way_sync"

# Entity platforms exposed under each sync config entry (HA-native UI buttons).
PLATFORMS: Final[list[str]] = ["switch"]

CONF_NAME: Final = "name"
CONF_ENTITIES: Final = "entities"
CONF_DIRECTION: Final = "direction"
CONF_DEBOUNCE_MS: Final = "debounce_ms"
CONF_DELAY_MS: Final = "delay_ms"
CONF_ENABLED: Final = "enabled"

DIRECTION_TWO_WAY: Final = "two_way"
DIRECTION_ONE_WAY: Final = "one_way"

DEFAULT_DEBOUNCE_MS: Final = 350
DEFAULT_ECHO_TTL_S: Final = 5.0
DEFAULT_RETRY_ATTEMPTS: Final = 5
DEFAULT_RETRY_BASE_DELAY_S: Final = 0.5
QUEUE_MAX_SIZE: Final = 1024
WORKER_CONCURRENCY: Final = 2
MIN_OUTBOUND_INTERVAL_S: Final = 0.05
MAX_CONCURRENT_APPLIES: Final = 8

# Writable domains: align with HA KNX platforms + common HA counterparts.
# KNX exposes: light/switch/cover/climate/fan/scene/number/select/text/button/...
# Sensors / binary_sensors / weather are read-only and intentionally omitted.
SYNCABLE_DOMAINS: Final[tuple[str, ...]] = (
    "light",
    "switch",
    "cover",
    "fan",
    "climate",
    "lock",
    "media_player",
    "number",
    "input_number",
    "select",
    "input_select",
    "input_boolean",
    "input_text",
    "text",
    "humidifier",
    "water_heater",
    "vacuum",
    "scene",
    "script",
    "automation",
    "valve",
    "siren",
    "button",
)

# Domains that only expose on/off style control across domain boundaries.
TOGGLE_DOMAINS: Final[frozenset[str]] = frozenset(
    {
        "light",
        "switch",
        "fan",
        "input_boolean",
        "automation",
        "script",
        "siren",
        "humidifier",
        "media_player",
        "vacuum",
        "water_heater",
        "climate",
        "cover",
        "valve",
    }
)

LIGHT_ATTRIBUTES: Final[tuple[str, ...]] = (
    "brightness",
    "color_temp_kelvin",
    "color_temp",
    "rgb_color",
    "hs_color",
    "xy_color",
    "effect",
)

COVER_ATTRIBUTES: Final[tuple[str, ...]] = (
    "current_cover_position",
    "current_cover_tilt_position",
)

FAN_ATTRIBUTES: Final[tuple[str, ...]] = (
    "percentage",
    "preset_mode",
    "oscillating",
    "direction",
)

CLIMATE_ATTRIBUTES: Final[tuple[str, ...]] = (
    "temperature",
    "target_temp_high",
    "target_temp_low",
    "hvac_mode",
    "fan_mode",
    "swing_mode",
    "humidity",
)

EVENT_SYNC_APPLIED: Final = f"{DOMAIN}_sync_applied"
