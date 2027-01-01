"""One entry per receiver."""

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import DOMAIN, ERRORS
from .client import Receiver


class InsightFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                host = user_input["host"].strip()
                pin = user_input.get("pin", "").replace(":", "").strip()
                if pin and len(pin) != 64:
                    raise ValueError
                receiver = Receiver(async_get_clientsession(self.hass), host, pin)
                model = await receiver.identify()
                await self.async_set_unique_id(receiver.host)
                self._abort_if_unique_id_configured()
                await receiver.snapshot(model)
            except ERRORS:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=model,
                    data={"host": receiver.host, "model": model, "pin": pin},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required("host"): str, vol.Optional("pin"): str}
            ),
            errors=errors,
        )
