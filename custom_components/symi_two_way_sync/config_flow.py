"""Config flow for SYMI 双向同步."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_DEBOUNCE_MS,
    CONF_DELAY_MS,
    CONF_DIRECTION,
    CONF_ENABLED,
    CONF_ENTITIES,
    CONF_NAME,
    DEFAULT_DEBOUNCE_MS,
    DIRECTION_ONE_WAY,
    DIRECTION_TWO_WAY,
    DOMAIN,
    SYNCABLE_DOMAINS,
)


def _group_schema(
    defaults: dict[str, Any] | None = None,
) -> vol.Schema:
    d = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_NAME, default=d.get(CONF_NAME, "")
            ): TextSelector(),
            vol.Required(
                CONF_ENTITIES, default=d.get(CONF_ENTITIES, [])
            ): EntitySelector(
                EntitySelectorConfig(
                    multiple=True,
                    domain=list(SYNCABLE_DOMAINS),
                )
            ),
            vol.Required(
                CONF_DIRECTION,
                default=d.get(CONF_DIRECTION, DIRECTION_TWO_WAY),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[DIRECTION_TWO_WAY, DIRECTION_ONE_WAY],
                    mode=SelectSelectorMode.LIST,
                    translation_key="direction",
                )
            ),
            vol.Required(
                CONF_DEBOUNCE_MS,
                default=d.get(CONF_DEBOUNCE_MS, DEFAULT_DEBOUNCE_MS),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0, max=10000, step=50, mode=NumberSelectorMode.BOX, unit_of_measurement="ms"
                )
            ),
            vol.Required(
                CONF_DELAY_MS, default=d.get(CONF_DELAY_MS, 0)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0, max=10000, step=50, mode=NumberSelectorMode.BOX, unit_of_measurement="ms"
                )
            ),
            vol.Required(
                CONF_ENABLED, default=d.get(CONF_ENABLED, True)
            ): BooleanSelector(),
        }
    )


def _validate(user_input: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    name = str(user_input.get(CONF_NAME) or "").strip()
    entities = user_input.get(CONF_ENTITIES) or []
    if not name:
        errors[CONF_NAME] = "name_required"
    if not isinstance(entities, list) or len(entities) < 2:
        errors[CONF_ENTITIES] = "need_two_entities"
    elif len(set(entities)) != len(entities):
        errors[CONF_ENTITIES] = "duplicate_entities"
    return errors


def _normalize(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_NAME: str(user_input[CONF_NAME]).strip(),
        CONF_ENTITIES: list(user_input[CONF_ENTITIES]),
        CONF_DIRECTION: user_input.get(CONF_DIRECTION, DIRECTION_TWO_WAY),
        CONF_DEBOUNCE_MS: int(user_input.get(CONF_DEBOUNCE_MS, DEFAULT_DEBOUNCE_MS)),
        CONF_DELAY_MS: int(user_input.get(CONF_DELAY_MS, 0)),
        CONF_ENABLED: bool(user_input.get(CONF_ENABLED, True)),
    }


class SymiTwoWaySyncConfigFlow(ConfigFlow, domain=DOMAIN):
    """添加一组双向同步。"""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                data = _normalize(user_input)
                # Unique by sorted entity set so the same pair isn't added twice.
                unique = "|".join(sorted(data[CONF_ENTITIES]))
                await self.async_set_unique_id(unique)
                self._abort_if_unique_id_configured()
                title = data[CONF_NAME] or " <-> ".join(data[CONF_ENTITIES][:2])
                return self.async_create_entry(title=title, data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=_group_schema(user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SymiTwoWaySyncOptionsFlow()


class SymiTwoWaySyncOptionsFlow(OptionsFlow):
    """修改同步组（保存后由 update_listener 重载）。"""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self.config_entry
        current = {**entry.data, **entry.options}

        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                data = _normalize(user_input)
                self.hass.config_entries.async_update_entry(
                    entry,
                    title=data[CONF_NAME],
                    data=data,
                    options={},
                )
                return self.async_create_entry(title="", data={})

        return self.async_show_form(
            step_id="init",
            data_schema=_group_schema(current),
            errors=errors,
        )
