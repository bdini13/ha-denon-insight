"""Local Denon telemetry."""

import logging
from datetime import timedelta
from xml.etree.ElementTree import ParseError

from aiohttp import ClientError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import Receiver

DOMAIN = "denon_insight"
ERRORS = (ClientError, TimeoutError, ValueError, ParseError)


async def async_setup_entry(hass, entry):
    receiver = Receiver(
        async_get_clientsession(hass), entry.data["host"], entry.data.get("pin", "")
    )

    async def refresh():
        try:
            start = coordinator.audio_versions.copy()
            data = await receiver.snapshot(entry.data["model"])
            for key, version in coordinator.audio_versions.items():
                if start.get(key) != version:
                    data[key] = coordinator.data.get(key)
            return data
        except ERRORS as err:
            raise UpdateFailed("Cannot read receiver") from err

    coordinator = DataUpdateCoordinator(
        hass,
        logging.getLogger(__name__),
        config_entry=entry,
        name=DOMAIN,
        update_method=refresh,
        update_interval=timedelta(seconds=90),
        always_update=False,
    )
    coordinator.audio_versions = {}
    coordinator.audio_watchers = {}
    coordinator.audio_epoch = 0
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor", "select"])
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, ["sensor", "select"])
