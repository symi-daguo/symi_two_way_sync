"""Sync engine: queue + debounce + origin-stamped echo guard.

Anti-loop contract:
1. Before every outbound service call, stamp the intended payload signature
   into a per-entity echo map.
2. On state_changed, drop the event if its payload signature matches a
   recent stamp (and consume it). Time-window-only guards are not used.
3. Skip enqueue when the target already matches the desired payload.
4. Per-entity write lock serializes applies to the same target.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Any, Callable

from .const import (
    CLIMATE_ATTRIBUTES,
    CONF_DEBOUNCE_MS,
    CONF_DELAY_MS,
    CONF_DIRECTION,
    CONF_ENTITIES,
    CONF_NAME,
    COVER_ATTRIBUTES,
    DEFAULT_DEBOUNCE_MS,
    DEFAULT_ECHO_TTL_S,
    DEFAULT_RETRY_ATTEMPTS,
    DEFAULT_RETRY_BASE_DELAY_S,
    DIRECTION_ONE_WAY,
    DIRECTION_TWO_WAY,
    EVENT_SYNC_APPLIED,
    FAN_ATTRIBUTES,
    MAX_CONCURRENT_APPLIES,
    MIN_OUTBOUND_INTERVAL_S,
    QUEUE_MAX_SIZE,
    SYNCABLE_DOMAINS,
    TOGGLE_DOMAINS,
    WORKER_CONCURRENCY,
)
from .exceptions import ApplyFailedError, EntityUnavailableError

if TYPE_CHECKING:
    from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State

_LOGGER = logging.getLogger(__name__)

_ON_STATES = frozenset({"on", "open", "opening", "playing", "home", "unlocked", "heat", "cool", "auto", "dry", "fan_only"})
_OFF_STATES = frozenset({"off", "closed", "closing", "idle", "locked", "standby", "paused"})


def entity_kind(entity_id: str) -> str:
    return entity_id.split(".", 1)[0] if "." in entity_id else ""


def _is_on(state: str) -> bool | None:
    if state in _ON_STATES:
        return True
    if state in _OFF_STATES:
        return False
    return None


def extract_payload(state: "State", kind: str) -> dict[str, Any]:
    """Build the sync payload from a HA state."""
    attrs = state.attributes or {}
    payload: dict[str, Any] = {"state": state.state}

    if kind == "light":
        if attrs.get("brightness") is not None:
            payload["brightness"] = attrs["brightness"]
        if attrs.get("effect") is not None:
            payload["effect"] = attrs["effect"]
        # Keep only the active color mode to avoid HA Color descriptors conflict.
        mode = attrs.get("color_mode")
        if mode == "color_temp":
            if attrs.get("color_temp_kelvin") is not None:
                payload["color_temp_kelvin"] = attrs["color_temp_kelvin"]
            elif attrs.get("color_temp") is not None:
                payload["color_temp"] = attrs["color_temp"]
        elif mode == "rgb" and attrs.get("rgb_color") is not None:
            payload["rgb_color"] = attrs["rgb_color"]
        elif mode == "hs" and attrs.get("hs_color") is not None:
            payload["hs_color"] = attrs["hs_color"]
        elif mode == "xy" and attrs.get("xy_color") is not None:
            payload["xy_color"] = attrs["xy_color"]
        else:
            # Fallback priority when color_mode missing
            if attrs.get("color_temp_kelvin") is not None:
                payload["color_temp_kelvin"] = attrs["color_temp_kelvin"]
            elif attrs.get("color_temp") is not None:
                payload["color_temp"] = attrs["color_temp"]
            elif attrs.get("rgb_color") is not None:
                payload["rgb_color"] = attrs["rgb_color"]
            elif attrs.get("hs_color") is not None:
                payload["hs_color"] = attrs["hs_color"]
            elif attrs.get("xy_color") is not None:
                payload["xy_color"] = attrs["xy_color"]
    elif kind == "cover":
        for key in COVER_ATTRIBUTES:
            if key in attrs and attrs[key] is not None:
                payload[key] = attrs[key]
    elif kind == "fan":
        for key in FAN_ATTRIBUTES:
            if key in attrs and attrs[key] is not None:
                payload[key] = attrs[key]
    elif kind == "climate":
        for key in CLIMATE_ATTRIBUTES:
            if key in attrs and attrs[key] is not None:
                payload[key] = attrs[key]
        if "temperature" not in payload and attrs.get("temperature") is not None:
            payload["temperature"] = attrs["temperature"]
    elif kind in ("number", "input_number"):
        try:
            payload["value"] = float(state.state)
        except (TypeError, ValueError):
            pass
    elif kind in ("select", "input_select"):
        payload["option"] = state.state
    elif kind in ("input_text", "text"):
        payload["value"] = state.state
    elif kind == "button":
        # Momentary — only used as a fire-once trigger to peer button/scene/script.
        payload["pressed"] = True
    elif kind == "humidifier":
        if "humidity" in attrs:
            payload["humidity"] = attrs["humidity"]
        if "mode" in attrs:
            payload["mode"] = attrs["mode"]
    elif kind == "water_heater":
        if "temperature" in attrs:
            payload["temperature"] = attrs["temperature"]
        if "operation_mode" in attrs:
            payload["operation_mode"] = attrs["operation_mode"]
    elif kind == "media_player":
        if "volume_level" in attrs:
            payload["volume_level"] = attrs["volume_level"]
        if "is_volume_muted" in attrs:
            payload["is_volume_muted"] = attrs["is_volume_muted"]
    elif kind == "lock":
        pass
    elif kind == "valve":
        if "current_position" in attrs:
            payload["current_position"] = attrs["current_position"]

    return payload


def convert_payload(
    payload: dict[str, Any], source_kind: str, target_kind: str
) -> dict[str, Any] | None:
    """Adapt a source payload for a (possibly different) target domain."""
    if source_kind == target_kind:
        return dict(payload)

    # Same-family numeric helpers
    if source_kind in ("number", "input_number") and target_kind in (
        "number",
        "input_number",
    ):
        return {"state": payload.get("state"), "value": payload.get("value", payload.get("state"))}
    if source_kind in ("select", "input_select") and target_kind in (
        "select",
        "input_select",
    ):
        return {"state": payload.get("state"), "option": payload.get("option", payload.get("state"))}

    if source_kind in ("input_text", "text") and target_kind in ("input_text", "text"):
        return {"state": payload.get("state"), "value": payload.get("value", payload.get("state"))}

    # Climate ↔ climate already handled by same-domain. Climate ↔ number: setpoint.
    if source_kind == "climate" and target_kind in ("number", "input_number"):
        temp = payload.get("temperature")
        if temp is None:
            return None
        return {"state": str(temp), "value": float(temp)}
    if source_kind in ("number", "input_number") and target_kind == "climate":
        try:
            temp = float(payload.get("value", payload.get("state")))
        except (TypeError, ValueError):
            return None
        return {"state": "heat", "temperature": temp, "hvac_mode": "heat"}

    # Scene / button / script fire-once peers
    if source_kind in ("scene", "button", "script") and target_kind in (
        "scene",
        "button",
        "script",
    ):
        return {"state": "on", "pressed": True}

    # Cross-domain: only binary/on-off when both sides are toggleable.
    if source_kind in TOGGLE_DOMAINS and target_kind in TOGGLE_DOMAINS:
        flag = _is_on(str(payload.get("state", "")))
        if flag is None:
            return None
        return {"state": "on" if flag else "off"}

    # cover <-> valve position-ish
    if {source_kind, target_kind} <= {"cover", "valve"}:
        out = {"state": payload.get("state")}
        pos = payload.get("current_cover_position", payload.get("current_position"))
        if pos is not None:
            out["current_position" if target_kind == "valve" else "current_cover_position"] = pos
        return out

    # lock <-> switch/input_boolean
    if source_kind == "lock" and target_kind in TOGGLE_DOMAINS:
        return {"state": "off" if payload.get("state") == "locked" else "on"}
    if target_kind == "lock" and source_kind in TOGGLE_DOMAINS:
        return {"state": "unlocked" if payload.get("state") == "on" else "locked"}

    return None


def payloads_equal(a: dict[str, Any], b: dict[str, Any]) -> bool:
    if set(a) != set(b):
        # Compare intersection for soft equality when attrs differ by platform
        keys = set(a) & set(b)
        if "state" not in keys:
            return False
        return all(a[k] == b[k] for k in keys)
    return all(a[k] == b[k] for k in a)


def payload_signature(payload: dict[str, Any]) -> str:
    return repr(sorted(payload.items()))


class _Debouncer:
    """Thread-safe debouncer that always arms timers on the HA event loop."""

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop,
        delay_s: float,
        on_fire: Callable[[], None],
    ) -> None:
        self._loop = loop
        self._delay_s = max(delay_s, 0.0)
        self._on_fire = on_fire
        self._handle: asyncio.TimerHandle | None = None
        self._pending = False

    def trigger(self) -> None:
        self._pending = True
        self._loop.call_soon_threadsafe(self._arm)

    def _arm(self) -> None:
        if self._handle is not None:
            self._handle.cancel()
            self._handle = None
        if not self._pending:
            return
        if self._delay_s <= 0:
            self._fire()
            return
        self._handle = self._loop.call_later(self._delay_s, self._fire)

    def _fire(self) -> None:
        self._handle = None
        if not self._pending:
            return
        self._pending = False
        try:
            self._on_fire()
        except Exception:  # pragma: no cover
            _LOGGER.exception("防抖回调异常")

    def cancel(self) -> None:
        self._pending = False
        if self._handle is not None:
            self._handle.cancel()
            self._handle = None
        try:
            self._loop.call_soon_threadsafe(lambda: None)
        except RuntimeError:
            pass


class SymiSyncEngine:
    """One engine instance per config entry (one sync group)."""

    def __init__(self, hass: "HomeAssistant", group: dict[str, Any]) -> None:
        self.hass = hass
        self._group = group
        self._unsub: list[Callable[[], None]] = []
        self._debouncers: dict[str, _Debouncer] = {}
        self._entity_locks: dict[str, asyncio.Lock] = {}
        self._echo_map: dict[str, dict[str, float]] = {}
        self._seq = 0
        self._last_outbound_ts: dict[str, float] = {}
        self._queue: asyncio.Queue[
            tuple[str, dict[str, Any], str, str, int]
        ] = asyncio.Queue(maxsize=QUEUE_MAX_SIZE)
        self._workers: list[asyncio.Task[None]] = []
        self._inflight_sem = asyncio.Semaphore(MAX_CONCURRENT_APPLIES)
        self._stopping = False

    @property
    def group(self) -> dict[str, Any]:
        return self._group

    def update_group(self, group: dict[str, Any]) -> None:
        self._group = group

    async def async_start(self) -> None:
        self._stopping = False
        self._install_listeners()
        for _ in range(WORKER_CONCURRENCY):
            self._workers.append(self.hass.async_create_task(self._worker_loop()))

    async def async_stop(self) -> None:
        self._stopping = True
        for w in self._workers:
            w.cancel()
        if self._workers:
            await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()
        # Drain queue so pending items don't linger
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                break
        await self._teardown_listeners()
        for d in self._debouncers.values():
            d.cancel()
        self._debouncers.clear()
        self._entity_locks.clear()
        self._echo_map.clear()

    async def async_reload(self, group: dict[str, Any]) -> None:
        await self._teardown_listeners()
        self._group = group
        self._install_listeners()

    def _entity_ids(self) -> list[str]:
        return list(self._group.get(CONF_ENTITIES) or [])

    def _install_listeners(self) -> None:
        from homeassistant.helpers.event import async_track_state_change_event

        ids = self._entity_ids()
        if not ids or not self._group.get("enabled", True):
            return
        self._unsub.append(
            async_track_state_change_event(self.hass, ids, self._on_state_changed)
        )

    async def _teardown_listeners(self) -> None:
        for fn in self._unsub:
            fn()
        self._unsub.clear()

    def _on_state_changed(self, event: "Event[EventStateChangedData]") -> None:
        entity_id = event.data["entity_id"]
        new_state = event.data.get("new_state")
        if new_state is None:
            return
        if new_state.state in ("unavailable", "unknown"):
            return
        if self._consume_echo(entity_id, new_state):
            return

        self._seq += 1
        debounce_ms = int(self._group.get(CONF_DEBOUNCE_MS, DEFAULT_DEBOUNCE_MS))
        delay_ms = int(self._group.get(CONF_DELAY_MS, 0))
        total_ms = max(debounce_ms, delay_ms)

        deb = self._debouncers.get(entity_id)
        if deb is None:
            deb = _Debouncer(
                self.hass.loop,
                total_ms / 1000.0,
                self._make_dispatch_cb(entity_id),
            )
            self._debouncers[entity_id] = deb
        else:
            deb._delay_s = total_ms / 1000.0  # noqa: SLF001 — live retune
        deb.trigger()

    def _consume_echo(self, entity_id: str, new_state: "State") -> bool:
        kind = entity_kind(entity_id)
        payload = extract_payload(new_state, kind)
        sig = payload_signature(payload)
        bucket = self._echo_map.get(entity_id)
        if not bucket:
            return False
        now = time.monotonic()
        for key, ts in list(bucket.items()):
            if (now - ts) > DEFAULT_ECHO_TTL_S:
                bucket.pop(key, None)
        if sig in bucket:
            bucket.pop(sig, None)
            _LOGGER.debug("回环抑制: %s", entity_id)
            return True
        # Soft match: state-only for toggle echoes when attrs lag
        soft = payload_signature({"state": payload.get("state")})
        if soft in bucket:
            bucket.pop(soft, None)
            _LOGGER.debug("回环抑制(软): %s", entity_id)
            return True
        return False

    def _make_dispatch_cb(self, source_entity_id: str) -> Callable[[], None]:
        def _cb() -> None:
            # Always schedule from the event loop (debouncer guarantees that).
            self.hass.async_create_task(
                self._async_dispatch(source_entity_id, self._seq),
                name=f"symi_sync_dispatch_{source_entity_id}",
            )

        return _cb

    async def _async_dispatch(self, source_entity_id: str, observed_seq: int) -> None:
        if self._stopping or not self._group.get("enabled", True):
            return
        state = self.hass.states.get(source_entity_id)
        if state is None or state.state in ("unavailable", "unknown"):
            return

        entities = self._entity_ids()
        if source_entity_id not in entities:
            return

        direction = self._group.get(CONF_DIRECTION, DIRECTION_TWO_WAY)
        if direction == DIRECTION_ONE_WAY and entities.index(source_entity_id) != 0:
            return

        source_kind = entity_kind(source_entity_id)
        if source_kind not in SYNCABLE_DOMAINS:
            return
        payload = extract_payload(state, source_kind)

        for target in entities:
            if target == source_entity_id:
                continue
            target_kind = entity_kind(target)
            converted = convert_payload(payload, source_kind, target_kind)
            if converted is None:
                _LOGGER.debug("跳过不兼容: %s(%s) -> %s(%s)", source_entity_id, source_kind, target, target_kind)
                continue
            self._enqueue(target, converted, source_kind, target_kind, observed_seq)

    def _enqueue(
        self,
        target_entity_id: str,
        payload: dict[str, Any],
        source_kind: str,
        target_kind: str,
        seq: int,
    ) -> None:
        tgt_state = self.hass.states.get(target_entity_id)
        if tgt_state is not None and tgt_state.state not in ("unavailable", "unknown"):
            tgt_payload = extract_payload(tgt_state, target_kind)
            # Equality in target-kind space
            cmp = convert_payload(tgt_payload, target_kind, target_kind) or tgt_payload
            if payloads_equal(cmp, payload) or (
                cmp.get("state") == payload.get("state")
                and source_kind != target_kind
                and set(payload.keys()) <= {"state"}
            ):
                return

        now = time.monotonic()
        if (now - self._last_outbound_ts.get(target_entity_id, 0.0)) < MIN_OUTBOUND_INTERVAL_S:
            return
        try:
            self._queue.put_nowait((target_entity_id, payload, source_kind, target_kind, seq))
        except asyncio.QueueFull:
            _LOGGER.error("同步队列已满,丢弃 -> %s", target_entity_id)

    async def _worker_loop(self) -> None:
        while not self._stopping:
            try:
                item = await self._queue.get()
            except asyncio.CancelledError:
                return
            target, payload, source_kind, target_kind, seq = item
            try:
                await self._apply_with_retry(target, payload, target_kind, seq)
                self._last_outbound_ts[target] = time.monotonic()
                self.hass.bus.async_fire(
                    EVENT_SYNC_APPLIED,
                    {
                        "group": self._group.get(CONF_NAME),
                        "target": target,
                        "source_kind": source_kind,
                        "target_kind": target_kind,
                        "seq": seq,
                    },
                )
            except ApplyFailedError as err:
                _LOGGER.error("同步永久失败: target=%s err=%s", target, err)
            except Exception:  # pragma: no cover
                _LOGGER.exception("同步 worker 异常")

    async def _apply_with_retry(
        self,
        target_entity_id: str,
        payload: dict[str, Any],
        kind: str,
        seq: int,
    ) -> None:
        async with self._inflight_sem:
            lock = self._entity_locks.setdefault(target_entity_id, asyncio.Lock())
            async with lock:
                if self._stopping:
                    return
                last_err: Exception | None = None
                for attempt in range(1, DEFAULT_RETRY_ATTEMPTS + 1):
                    try:
                        await self._apply_once(target_entity_id, payload, kind)
                        return
                    except EntityUnavailableError as err:
                        last_err = err
                    except Exception as err:  # noqa: BLE001
                        last_err = err
                        _LOGGER.warning(
                            "同步失败(%d/%d): %s %s",
                            attempt,
                            DEFAULT_RETRY_ATTEMPTS,
                            target_entity_id,
                            err,
                        )
                    await asyncio.sleep(DEFAULT_RETRY_BASE_DELAY_S * (2 ** (attempt - 1)))
                raise ApplyFailedError(f"{target_entity_id}: {last_err}")

    async def _apply_once(
        self, target_entity_id: str, payload: dict[str, Any], kind: str
    ) -> None:
        state = self.hass.states.get(target_entity_id)
        if state is None:
            raise EntityUnavailableError(target_entity_id)
        if state.state in ("unavailable", "unknown"):
            raise EntityUnavailableError(target_entity_id)

        call = resolve_service_call(kind, payload)
        if call is None:
            return

        # Stamp echo before the write so the resulting state_changed is dropped.
        expected = dict(payload)
        bucket = self._echo_map.setdefault(target_entity_id, {})
        now = time.monotonic()
        bucket[payload_signature(expected)] = now
        bucket[payload_signature({"state": expected.get("state")})] = now

        domain, service, data = call
        data = {**data, "entity_id": target_entity_id}
        await self.hass.services.async_call(domain, service, data, blocking=True)

    def describe(self) -> dict[str, Any]:
        return {
            "name": self._group.get(CONF_NAME),
            "entities": self._entity_ids(),
            "direction": self._group.get(CONF_DIRECTION, DIRECTION_TWO_WAY),
            "debounce_ms": self._group.get(CONF_DEBOUNCE_MS, DEFAULT_DEBOUNCE_MS),
            "enabled": self._group.get("enabled", True),
            "queue_size": self._queue.qsize(),
            "echo_buckets": {k: len(v) for k, v in self._echo_map.items()},
            "seq": self._seq,
        }


def resolve_service_call(
    kind: str, payload: dict[str, Any]
) -> tuple[str, str, dict[str, Any]] | None:
    """Map payload -> (domain, service, data)."""
    state = str(payload.get("state", ""))
    data: dict[str, Any] = {}

    if kind == "light":
        if state == "off" or _is_on(state) is False:
            return "light", "turn_off", data
        # HA forbids sending multiple color descriptors in one turn_on call.
        if "brightness" in payload and payload["brightness"] is not None:
            data["brightness"] = payload["brightness"]
        if "effect" in payload and payload["effect"] is not None:
            data["effect"] = payload["effect"]
        if payload.get("color_temp_kelvin") is not None:
            data["color_temp_kelvin"] = payload["color_temp_kelvin"]
        elif payload.get("color_temp") is not None:
            data["color_temp"] = payload["color_temp"]
        elif payload.get("rgb_color") is not None:
            data["rgb_color"] = payload["rgb_color"]
        elif payload.get("hs_color") is not None:
            data["hs_color"] = payload["hs_color"]
        elif payload.get("xy_color") is not None:
            data["xy_color"] = payload["xy_color"]
        return "light", "turn_on", data

    if kind in ("switch", "input_boolean", "automation", "siren"):
        if _is_on(state) is False or state == "off":
            return kind, "turn_off", data
        return kind, "turn_on", data

    if kind == "script":
        if _is_on(state) is False or state == "off":
            return "script", "turn_off", data
        return "script", "turn_on", data

    if kind == "cover":
        if "current_cover_position" in payload:
            return "cover", "set_cover_position", {
                "position": int(payload["current_cover_position"])
            }
        if "current_cover_tilt_position" in payload:
            return "cover", "set_cover_tilt_position", {
                "tilt_position": int(payload["current_cover_tilt_position"])
            }
        if state in ("open", "opening"):
            return "cover", "open_cover", data
        if state in ("closed", "closing"):
            return "cover", "close_cover", data
        if state == "stop":
            return "cover", "stop_cover", data
        return None

    if kind == "valve":
        if "current_position" in payload:
            return "valve", "set_valve_position", {"position": int(payload["current_position"])}
        if state in ("open", "opening", "on"):
            return "valve", "open_valve", data
        if state in ("closed", "closing", "off"):
            return "valve", "close_valve", data
        return None

    if kind == "fan":
        if _is_on(state) is False or state == "off":
            return "fan", "turn_off", data
        # Prefer dedicated setters when only speed/preset changed (新风常见).
        if "percentage" in payload and len([k for k in payload if k != "state"]) == 1:
            return "fan", "set_percentage", {"percentage": int(payload["percentage"])}
        if "preset_mode" in payload and "percentage" not in payload:
            return "fan", "set_preset_mode", {"preset_mode": payload["preset_mode"]}
        for key in ("percentage", "preset_mode", "oscillating", "direction"):
            if key in payload:
                data[key] = payload[key]
        return "fan", "turn_on", data

    if kind == "climate":
        # Prefer set_temperature (may include hvac_mode) so setpoint + mode
        # land in one call — important for KNX floor heating / AC.
        if state == "off" or payload.get("hvac_mode") == "off":
            return "climate", "set_hvac_mode", {"hvac_mode": "off"}
        if any(k in payload for k in ("temperature", "target_temp_high", "target_temp_low")):
            for k in ("temperature", "target_temp_high", "target_temp_low", "hvac_mode"):
                if k in payload and payload[k] is not None:
                    data[k] = payload[k]
            return "climate", "set_temperature", data
        if "hvac_mode" in payload and payload["hvac_mode"] is not None:
            return "climate", "set_hvac_mode", {"hvac_mode": payload["hvac_mode"]}
        if "fan_mode" in payload:
            return "climate", "set_fan_mode", {"fan_mode": payload["fan_mode"]}
        if "swing_mode" in payload:
            return "climate", "set_swing_mode", {"swing_mode": payload["swing_mode"]}
        if "humidity" in payload:
            return "climate", "set_humidity", {"humidity": payload["humidity"]}
        return "climate", "turn_on", data

    if kind == "lock":
        if state == "locked" or state == "off":
            return "lock", "lock", data
        return "lock", "unlock", data

    if kind == "media_player":
        if "volume_level" in payload:
            return "media_player", "volume_set", {"volume_level": payload["volume_level"]}
        if "is_volume_muted" in payload:
            return "media_player", "volume_mute", {"is_volume_muted": payload["is_volume_muted"]}
        if state in ("playing", "on"):
            return "media_player", "media_play", data
        if state in ("paused",):
            return "media_player", "media_pause", data
        if state in ("idle", "off", "standby"):
            return "media_player", "turn_off", data
        return None

    if kind in ("number", "input_number"):
        value = payload.get("value", payload.get("state"))
        if value is None:
            return None
        return kind, "set_value", {"value": float(value)}

    if kind in ("select", "input_select"):
        option = payload.get("option", payload.get("state"))
        if option is None:
            return None
        return kind, "select_option", {"option": option}

    if kind == "input_text":
        value = payload.get("value", payload.get("state"))
        if value is None:
            return None
        return "input_text", "set_value", {"value": str(value)}

    if kind == "text":
        value = payload.get("value", payload.get("state"))
        if value is None:
            return None
        return "text", "set_value", {"value": str(value)}

    if kind == "button":
        return "button", "press", data

    if kind == "humidifier":
        if state == "off":
            return "humidifier", "turn_off", data
        if "humidity" in payload:
            return "humidifier", "set_humidity", {"humidity": payload["humidity"]}
        if "mode" in payload:
            return "humidifier", "set_mode", {"mode": payload["mode"]}
        return "humidifier", "turn_on", data

    if kind == "water_heater":
        if state == "off":
            return "water_heater", "turn_off", data
        if "temperature" in payload:
            return "water_heater", "set_temperature", {"temperature": payload["temperature"]}
        if "operation_mode" in payload:
            return "water_heater", "set_operation_mode", {
                "operation_mode": payload["operation_mode"]
            }
        return "water_heater", "turn_on", data

    if kind == "vacuum":
        if state in ("docked", "idle", "off"):
            return "vacuum", "return_to_base", data
        return "vacuum", "start", data

    if kind == "scene":
        return "scene", "turn_on", data

    return None
