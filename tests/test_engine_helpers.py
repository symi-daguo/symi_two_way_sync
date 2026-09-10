"""Pure-helper checks for the sync engine (no Home Assistant required)."""
from __future__ import annotations

from custom_components.symi_two_way_sync.engine import (
    convert_payload,
    payload_signature,
    payloads_equal,
    resolve_service_call,
)


def test_same_domain_light_passthrough() -> None:
    payload = {"state": "on", "brightness": 128}
    assert convert_payload(payload, "light", "light") == payload


def test_cross_domain_switch_light() -> None:
    assert convert_payload({"state": "on"}, "switch", "light") == {"state": "on"}
    assert convert_payload({"state": "off"}, "light", "switch") == {"state": "off"}
    assert convert_payload({"state": "unavailable"}, "switch", "light") is None


def test_incompatible_domains() -> None:
    assert convert_payload({"state": "22"}, "climate", "light") is None


def test_echo_signature_stable() -> None:
    a = {"state": "on", "brightness": 10}
    b = {"brightness": 10, "state": "on"}
    assert payload_signature(a) == payload_signature(b)
    assert payloads_equal(a, b)


def test_resolve_light_and_cover() -> None:
    assert resolve_service_call("light", {"state": "off"}) == ("light", "turn_off", {})
    domain, service, data = resolve_service_call(
        "light", {"state": "on", "brightness": 200}
    )
    assert (domain, service) == ("light", "turn_on")
    assert data["brightness"] == 200

    domain, service, data = resolve_service_call(
        "cover", {"state": "open", "current_cover_position": 40}
    )
    assert (domain, service) == ("cover", "set_cover_position")
    assert data["position"] == 40


def test_light_single_color_descriptor() -> None:
    domain, service, data = resolve_service_call(
        "light",
        {
            "state": "on",
            "brightness": 100,
            "rgb_color": [1, 2, 3],
            "hs_color": [10, 20],
            "xy_color": [0.1, 0.2],
            "color_temp_kelvin": 3000,
        },
    )
    assert (domain, service) == ("light", "turn_on")
    assert data["brightness"] == 100
    assert data["color_temp_kelvin"] == 3000
    assert "rgb_color" not in data
    assert "hs_color" not in data
    assert "xy_color" not in data


def test_climate_set_temperature_prefers_combined() -> None:
    domain, service, data = resolve_service_call(
        "climate",
        {"state": "heat", "temperature": 24, "hvac_mode": "heat"},
    )
    assert (domain, service) == ("climate", "set_temperature")
    assert data["temperature"] == 24
    assert data["hvac_mode"] == "heat"


def test_fan_percentage_setter() -> None:
    domain, service, data = resolve_service_call(
        "fan", {"state": "on", "percentage": 40}
    )
    assert (domain, service) == ("fan", "set_percentage")
    assert data["percentage"] == 40


def test_climate_number_bridge() -> None:
    assert convert_payload(
        {"state": "heat", "temperature": 22}, "climate", "input_number"
    ) == {"state": "22", "value": 22.0}
    out = convert_payload({"state": "22", "value": 22}, "number", "climate")
    assert out is not None
    assert out["temperature"] == 22


def test_scene_button_bridge() -> None:
    assert convert_payload({"state": "on"}, "scene", "button") == {
        "state": "on",
        "pressed": True,
    }
    assert resolve_service_call("button", {"pressed": True}) == ("button", "press", {})
    assert resolve_service_call("scene", {"state": "on"}) == ("scene", "turn_on", {})


if __name__ == "__main__":
    test_same_domain_light_passthrough()
    test_cross_domain_switch_light()
    test_incompatible_domains()
    test_echo_signature_stable()
    test_resolve_light_and_cover()
    test_light_single_color_descriptor()
    test_climate_set_temperature_prefers_combined()
    test_fan_percentage_setter()
    test_climate_number_bridge()
    test_scene_button_bridge()
    print("ok")
