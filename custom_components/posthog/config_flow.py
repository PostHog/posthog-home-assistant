from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_API_KEY, CONF_DOMAINS, CONF_ENTITIES, CONF_HOST, DOMAIN, HOSTS

CONF_REGION = "region"


def _options_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(CONF_ENTITIES, default=defaults.get(CONF_ENTITIES, [])): selector.EntitySelector(
                selector.EntitySelectorConfig(multiple=True)
            ),
            vol.Optional(CONF_DOMAINS, default=defaults.get(CONF_DOMAINS, [])): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["sensor", "binary_sensor", "light", "switch", "climate", "media_player", "person", "device_tracker", "cover", "lock"],
                    multiple=True,
                    custom_value=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )


class PostHogConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            if not api_key.startswith("phc_"):
                errors[CONF_API_KEY] = "invalid_project_token"
            else:
                await self.async_set_unique_id(api_key)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"PostHog ({user_input[CONF_REGION].upper()})",
                    data={CONF_HOST: HOSTS[user_input[CONF_REGION]], CONF_API_KEY: api_key},
                    options={CONF_ENTITIES: [], CONF_DOMAINS: []},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_REGION, default="eu"): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=list(HOSTS), translation_key="region")
                    ),
                    vol.Required(CONF_API_KEY): str,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return PostHogOptionsFlow()


class PostHogOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(step_id="init", data_schema=_options_schema(dict(self.config_entry.options)))
