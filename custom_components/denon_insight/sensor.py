"""Entities share one snapshot per device."""

from datetime import timedelta

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN
from .client import FIELDS
from .discovery import KEYS
from .hdmi import PAIR_FIELDS, signal_path
from .labels import LABELS


async def async_setup_entry(hass, entry, async_add_entities):
    sensors = [InsightSensor(entry, key) for group in FIELDS.values() for key in group]
    sensors.extend(InsightSensor(entry, key) for key in KEYS)
    async_add_entities([*sensors, ModeSensor(entry, False), ModeSensor(entry, True)])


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
        if self.key in KEYS:
            value = self.coordinator.data.get(self.key)
            if not value:
                return None
            if self.key == "available_sound_modes":
                return {"available_modes": list(value[1])}
            return {"channels": list(value)}
        if self.key in PAIR_FIELDS:
            return signal_path(self.native_value)
        label = LABELS.get(self.key, {}).get(self.native_value)
        return {"setting_label": label} if label is not None else None

    @property
    def native_value(self):
        value = self.coordinator.data.get(self.key)
        if value and self.key in KEYS:
            return value[0] if self.key == "available_sound_modes" else ", ".join(value)
        return value


class ModeSensor(SensorEntity):
    """Observe the existing native player; never use smoothed data for control."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_native_value = None

    def __init__(self, entry, stable):
        self.entry = entry
        self.stable = stable
        key = "stable_sound_mode" if stable else "reported_sound_mode"
        self._attr_name = key.replace("_", " ").capitalize()
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self.player = None
        self.source = None
        self.pending = None
        self.cancel = None
        self.unsubscribe = None
        self.closed = False

    @callback
    def stop_pending(self):
        if self.cancel:
            self.cancel()
        self.cancel = self.pending = None

    @callback
    def publish(self, value):
        if value != self._attr_native_value:
            self._attr_native_value = value
            self.async_write_ha_state()

    def sample(self):
        state = self.hass.states.get(self.player) if self.player else None
        if (
            not state
            or state.state not in ("on", "playing", "paused", "idle")
            or state.attributes.get("restored")
        ):
            return None, None
        source = state.attributes.get("source")
        mode = state.attributes.get("sound_mode_raw")
        if any(
            not isinstance(v, str)
            or v.strip().lower() in ("", "unknown", "unavailable", "---")
            for v in (source, mode)
        ):
            return None, None
        return source, mode

    @callback
    def observe(self, event=None):
        if self.closed:
            return
        source, mode = self.sample()
        if source != self.source:
            self.stop_pending()
            self.source = source
            if self.stable:
                self.publish(None)
        if not self.stable or not mode:
            self.publish(mode)
            return
        if mode == self.pending:
            return
        self.stop_pending()
        if mode == self._attr_native_value:
            return
        self.pending = mode

        @callback
        def confirm(now):
            if self.closed or self.cancel is not cancel:
                return
            self.cancel = self.pending = None
            if self.sample() == (source, mode):
                self.publish(mode)
            else:
                self.observe()

        cancel = self.cancel = async_call_later(self.hass, 3, confirm)

    def lookup(self):
        host = self.entry.data["host"]
        matches = [
            e
            for e in self.hass.config_entries.async_entries("denonavr")
            if e.data.get("host") == host
        ]
        if len(matches) != 1:
            return None
        e = matches[0]
        avr = getattr(e, "runtime_data", None)
        model = self.entry.data["model"]
        if (
            getattr(avr, "zone", None) != "Main"
            or getattr(avr, "host", None) != host
            or getattr(avr, "model_name", None) not in (model, f"Denon {model}")
        ):
            return None
        uid = e.unique_id if e.data.get("serial_number") is not None else e.entry_id
        return er.async_get(self.hass).async_get_entity_id(
            "media_player", "denonavr", f"{uid}-Main"
        )

    @callback
    def bind(self, now=None):
        if self.closed:
            return
        player = self.lookup()
        if player != self.player:
            if self.unsubscribe:
                self.unsubscribe()
            self.unsubscribe = None
            self.player = player
            self.stop_pending()
            self.source = None
            self.publish(None)
            if player:
                self.unsubscribe = async_track_state_change_event(
                    self.hass, [player], self.observe
                )
        self.observe()

    @callback
    def close(self):
        self.closed = True
        self.stop_pending()
        if self.unsubscribe:
            self.unsubscribe()

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self.close)
        self.async_on_remove(
            async_track_time_interval(self.hass, self.bind, timedelta(seconds=30))
        )
        self.bind()
