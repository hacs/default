
"""Configuration flow for the Sunket PV integration."""

from collections.abc import Mapping
import logging
from typing import Any
from urllib.parse import quote

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import selector

from .api import (
    SunketApi,
    SunketApiError,
    SunketAuthError,
    SunketConnectionError,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CONF_SERIAL = "serial"


class SunketPVConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the Sunket PV configuration flow."""

    VERSION = 1

    async def _validate_credentials(
        self,
        username: str,
        password: str,
        serial: str,
    ) -> None:
        """Authenticate and verify the inverter serial number."""

        session = async_get_clientsession(self.hass)

        api = SunketApi(
            session,
            username,
            password,
        )

        try:
            await api.async_login()

            encoded_serial = quote(serial, safe="")

            await api.async_get_data(
                f"/api/v1/inverter/{encoded_serial}/flow"
            )

        finally:
            api.clear_authentication()

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the initial setup step."""

        errors: dict[str, str] = {}

        if user_input is not None:
            user_input = dict(user_input)

            user_input[CONF_USERNAME] = user_input[CONF_USERNAME].strip()
            user_input[CONF_SERIAL] = user_input[CONF_SERIAL].strip()

            if not user_input[CONF_USERNAME] or not user_input[CONF_SERIAL]:
                errors["base"] = "invalid_input"

            else:
                await self.async_set_unique_id(
                    user_input[CONF_SERIAL]
                )
                self._abort_if_unique_id_configured()

                try:
                    await self._validate_credentials(
                        user_input[CONF_USERNAME],
                        user_input[CONF_PASSWORD],
                        user_input[CONF_SERIAL],
                    )

                except SunketAuthError:
                    errors["base"] = "invalid_auth"

                except SunketConnectionError:
                    errors["base"] = "cannot_connect"

                except SunketApiError:
                    _LOGGER.warning(
                        "PV Pro returned an unexpected response "
                        "during inverter verification."
                    )
                    errors["base"] = "unknown"

                except Exception:
                    _LOGGER.exception(
                        "Unexpected error during PV Pro setup"
                    )
                    errors["base"] = "unknown"

                if not errors:
                    return self.async_create_entry(
                        title="Sunket PV",
                        data=user_input,
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME): vol.All(
                    str,
                    vol.Length(min=1),
                ),
                vol.Required(CONF_PASSWORD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
                vol.Required(CONF_SERIAL): vol.All(
                    str,
                    vol.Length(min=1),
                ),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_reauth(
        self,
        entry_data: Mapping[str, Any],
    ) -> ConfigFlowResult:
        """Start the reauthentication flow."""

        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Ask for new PV Pro credentials."""

        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            user_input = dict(user_input)
            user_input[CONF_USERNAME] = user_input[CONF_USERNAME].strip()

            if not user_input[CONF_USERNAME]:
                errors["base"] = "invalid_input"

            else:
                try:
                    await self._validate_credentials(
                        user_input[CONF_USERNAME],
                        user_input[CONF_PASSWORD],
                        entry.data[CONF_SERIAL],
                    )

                except SunketAuthError:
                    errors["base"] = "invalid_auth"

                except SunketConnectionError:
                    errors["base"] = "cannot_connect"

                except SunketApiError:
                    _LOGGER.warning(
                        "PV Pro returned an unexpected response "
                        "during reauthentication."
                    )
                    errors["base"] = "unknown"

                except Exception:
                    _LOGGER.exception(
                        "Unexpected error during PV Pro reauthentication"
                    )
                    errors["base"] = "unknown"

                if not errors:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            CONF_USERNAME: user_input[CONF_USERNAME],
                            CONF_PASSWORD: user_input[CONF_PASSWORD],
                        },
                    )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_USERNAME,
                    default=entry.data[CONF_USERNAME],
                ): vol.All(
                    str,
                    vol.Length(min=1),
                ),
                vol.Required(CONF_PASSWORD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
        )
