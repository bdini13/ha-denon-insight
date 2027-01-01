"""Entities share one snapshot per device."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN
from .client import FIELDS
from .hdmi import PAIR_FIELDS, signal_path
from .labels import LABELS


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        InsightSensor(entry, key) for group in FIELDS.values() for key in group
    )


class InsightSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry, key):
        super().__init__(entry.runtime_data)
        self.key = key
        self._attr_name = key.replace("_", " ").capitalize()
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer="Denon",
            model=entry.data["model"],
            name=entry.title,
        )

    @property
    def extra_state_attributes(self):
        """Keep raw states compatible with existing automations."""
        if self.key in PAIR_FIELDS:
            return signal_path(self.native_value)
        label = LABELS.get(self.key, {}).get(self.native_value)
        return {"setting_label": label} if label is not None else None

    @property
    def native_value(self):
        return self.coordinator.data.get(self.key)
