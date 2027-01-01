"""Optional controls over the existing main-zone Denon connection."""

import asyncio
from datetime import timedelta

from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN, ERRORS
from .client import FIELDS, PROFILES, Receiver, parse
from .labels import LABELS

OPTIONS = {
    "mode": ["DIRECT", "PURE DIRECT", "STEREO"],
    "dialog": ["Off", "Low", "Medium", "High"],
    **{
        k: list(LABELS[k].values()) for k in ("dynamic_eq", "dynamic_volume", "mult_eq")
    },
}


def require(ok):
    if not ok:
        raise HomeAssistantError(
            "Audio setting unavailable or input changed. Check the receiver."
        )


def active(avr):
    return (
        avr is not None
        and avr.power == "ON"
        and avr.sound_mode != "ALL ZONE STEREO"
        and all(
            isinstance(v, str)
            and v.strip().lower() not in ("", "unknown", "unavailable", "---")
            for v in (avr.input_func, avr.sound_mode)
        )
    )


DECODERS = {"DTS SURROUND": "MULTI CH IN", "DOLBY DIGITAL": "DOLBY ATMOS"}


async def change(resolve, key, value, read, *, decoder_pending=None):
    avr = resolve()
    require(active(avr) and value in OPTIONS.get(key, ()))
    source, mode = avr.input_func, avr.sound_mode
    original_raw = getattr(avr, "sound_mode_raw", None)
    verifying_eq = False

    def guard():
        if verifying_eq and decoder_pending and decoder_pending():
            require(
                active(avr)
                and avr.input_func == source
                and mode in DECODERS
                and DECODERS[mode] == original_raw
            )
            return False
        require(resolve() is avr and active(avr) and avr.input_func == source)
        if key == "mode":
            return True
        raw = getattr(avr, "sound_mode_raw", None)
        if avr.sound_mode == mode and raw == original_raw:
            return True
        # Only the observed decoder pair is interchangeable, and only after
        # the single EQ write. A fresh, adjustable web read must still match.
        require(
            verifying_eq
            and mode in DECODERS
            and DECODERS[mode] == original_raw
            and avr.sound_mode in DECODERS
            and DECODERS[avr.sound_mode] == raw
        )
        return True

    retried = set()

    async def audyssey(*, phase):
        decoder = (avr.sound_mode, getattr(avr, "sound_mode_raw", None))
        while True:
            try:
                xml = parse((await read()).encode("utf8"))
                break
            except TimeoutError:
                if phase in retried:
                    raise HomeAssistantError(
                        f"Audyssey read timed out {phase} dispatch. Check the AVR."
                    ) from None
                retried.add(phase)
                await asyncio.sleep(0.5)
                if not guard():
                    return None
            except ERRORS as err:
                raise HomeAssistantError(
                    f"Audyssey read failed {phase} dispatch ({type(err).__name__}). Check the AVR."
                ) from None
        if not guard():
            return None
        # A reply sampled under the previous decoder cannot confirm the new one.
        if verifying_eq and decoder != (
            avr.sound_mode,
            getattr(avr, "sound_mode_raw", None),
        ):
            return None
        nodes = xml.findall(FIELDS["Audyssey"][key])
        require(xml.tag == "Audyssey" and len(nodes) == 1)
        node = nodes[0]
        require(node.get("display") != "1" and node.get("gray", "0") == "0")
        label = LABELS[key].get((node.text or "").strip())
        require(label is not None)
        return label

    if key == "mode":
        require(value in (avr.sound_mode_list or ()))
        if mode == value:
            return
        # No service queue between the all-zone check and SDK dispatch.
        guard()
        await avr.async_set_sound_mode(value)
    else:
        require("DIRECT" not in mode.upper())
        if key == "dialog":
            require(
                avr.telnet_healthy and avr.soundmode.dialog_enhancer in OPTIONS[key]
            )
            if avr.soundmode.dialog_enhancer == value:
                return
            await avr.soundmode.async_dialog_enhancer(value)
        else:
            # Native refresh errors may be swallowed. Require live web data.
            before = await audyssey(phase="before")
            if before == value:
                return
            try:
                async with asyncio.timeout(5):
                    if key == "dynamic_eq":
                        if value == "On":
                            await avr.async_dynamic_eq_on()
                        else:
                            await avr.async_dynamic_eq_off()
                    elif key == "mult_eq":
                        await avr.async_set_multieq(value)
                    else:
                        await avr.async_set_dynamicvol(value)
            except Exception as err:
                # denonavr is optional; its timeout class has a historical typo.
                if not isinstance(err, TimeoutError) and not (
                    type(err).__module__ == "denonavr.exceptions"
                    and type(err).__name__ in ("AvrTimoutError", "AvrTimeoutError")
                ):
                    raise
                # A missing acknowledgement is ambiguous. Only read from here.
            verifying_eq = key == "dynamic_eq"
    for _ in range(40):
        if not guard():
            await asyncio.sleep(0.5)
            continue
        if key == "mode":
            current = avr.sound_mode
        elif key == "dialog":
            require(avr.telnet_healthy)
            current = avr.soundmode.dialog_enhancer
        else:
            current = await audyssey(phase="after")
        if current == value:
            return
        await asyncio.sleep(0.5)
    raise HomeAssistantError(
        "Audio change unconfirmed. Check the receiver before retrying."
    )


NAMES = {
    "mode": "Listening mode",
    "dialog": "Dialogue enhancer",
    "dynamic_eq": "Dynamic EQ",
    "dynamic_volume": "Dynamic Volume",
    "mult_eq": "MultEQ",
}


async def async_setup_entry(hass, entry, async_add_entities):
    lock = asyncio.Lock()
    async_add_entities(AudioSelect(entry, k, lock) for k in OPTIONS)


def publish(coordinator, key, raw):
    # Notify both the selector and sensor without resetting the full poll timer.
    versions = coordinator.audio_versions
    versions[key] = versions.get(key, 0) + 1
    if coordinator.data.get(key) != raw:
        coordinator.data = {**coordinator.data, key: raw}
        coordinator.async_update_listeners()


class AudioSelect(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry, key, lock):
        super().__init__(entry.runtime_data)
        self.entry = entry
        self.key = key
        self.lock = lock
        self._attr_options = OPTIONS[key]
        self._attr_unique_id = f"{entry.entry_id}_control_{key}"
        self._attr_name = NAMES[key]
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    def binding(self, *, pending_only=False):
        data = self.entry.data
        matches = [
            e
            for e in self.hass.config_entries.async_entries("denonavr")
            if e.data.get("host") == data["host"]
        ]
        if len(matches) != 1:
            return None, None
        entry = matches[0]
        avr = getattr(entry, "runtime_data", None)
        if (
            avr is None
            or getattr(avr, "zone", None) != "Main"
            or getattr(avr, "model_name", None)
            not in (data["model"], f"Denon {data['model']}")
            or avr.host != data["host"]
            or data["model"] not in PROFILES
        ):
            return None, None
        serial = entry.data.get("serial_number")
        uid = f"{entry.unique_id if serial is not None else entry.entry_id}-Main"
        player = er.async_get(self.hass).async_get_entity_id(
            "media_player", "denonavr", uid
        )
        state = self.hass.states.get(player) if player else None
        if (
            not state
            or state.state not in ("playing", "on", "idle", "paused")
            or not active(avr)
            or state.attributes.get("source") != avr.input_func
        ):
            return None, None
        reported = state.attributes.get("sound_mode")
        if pending_only:
            # A stale HA mode may delay verification, never authorize a write.
            if not (
                reported != avr.sound_mode
                and reported in DECODERS
                and state.attributes.get("sound_mode_raw") == DECODERS[reported]
                and avr.sound_mode in DECODERS
                and getattr(avr, "sound_mode_raw", None) == DECODERS[avr.sound_mode]
            ):
                return None, None
        elif reported != avr.sound_mode:
            return None, None
        return avr, player

    @property
    def available(self):
        avr, _ = self.binding()
        if not super().available or not avr:
            return False
        if self.key == "mode":
            return all(m in (avr.sound_mode_list or ()) for m in self.options)
        if "DIRECT" in avr.sound_mode.upper():
            return False
        if self.key == "dialog":
            return (
                getattr(avr, "telnet_healthy", False)
                and getattr(getattr(avr, "soundmode", None), "dialog_enhancer", None)
                in self.options
            )
        return self.current_option is not None

    @property
    def current_option(self):
        avr, _ = self.binding()
        if not avr:
            return None
        if self.key == "mode":
            return avr.sound_mode if avr.sound_mode in self.options else None
        if self.key == "dialog":
            return getattr(getattr(avr, "soundmode", None), "dialog_enhancer", None)
        return LABELS[self.key].get(self.coordinator.data.get(self.key))

    async def read_audio(self):
        data = self.entry.data
        client = Receiver(
            async_get_clientsession(self.hass),
            data["host"],
            data.get("pin", ""),
        )
        scheme, port, _ = PROFILES[data["model"]]
        body = await client._read(
            f"{scheme}://{client.host}:{port}/ajax/audio/get_config?type=9"
        )
        return body.decode("utf8")

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if self.key not in FIELDS["Audyssey"]:
            return
        watchers = self.coordinator.audio_watchers
        watchers[self] = None
        self.async_on_remove(lambda: watchers.pop(self, None))
        self.async_on_remove(
            async_track_time_interval(self.hass, self.sync_audio, timedelta(seconds=5))
        )

    async def sync_audio(self, now):
        coord = self.coordinator
        watchers = coord.audio_watchers
        if (
            next(iter(watchers), None) is not self
            or self.hass is None
            or self.lock.locked()
            or not coord.last_update_success
        ):
            return
        avr, player = self.binding()
        if not avr or "DIRECT" in avr.sound_mode.upper():
            return
        epoch = coord.audio_epoch

        def identity():
            return avr.input_func, avr.sound_mode, getattr(avr, "sound_mode_raw", None)

        start = identity()
        try:
            xml = parse((await self.read_audio()).encode("utf8"))
            if xml.tag != "Audyssey":
                raise ValueError("Unexpected audio response")
        except ERRORS:
            xml = None
        if self not in watchers or self.hass is None:
            return
        current, target = self.binding()
        if (
            current is not avr
            or target != player
            or self.lock.locked()
            or epoch != coord.audio_epoch
            or not coord.last_update_success
            or start != identity()
        ):
            return
        for key in ("dynamic_eq", "mult_eq", "dynamic_volume"):
            nodes = xml.findall(FIELDS["Audyssey"][key]) if xml is not None else []
            raw = None
            if len(nodes) == 1 and nodes[0].get("display") != "1":
                value = (nodes[0].text or "").strip()
                if value in LABELS[key]:
                    raw = value
            publish(coord, key, raw)

    async def async_select_option(self, option):
        require(not self.lock.locked() and self.available)
        async with self.lock:
            avr, player = self.binding()
            require(avr is not None and player is not None)
            original = (avr.input_func, avr.sound_mode)
            context = self._context
            if context is None:
                raise HomeAssistantError("Missing Home Assistant caller context")
            if context.user_id is not None:
                user = await self.hass.auth.async_get_user(context.user_id)
                require(
                    user is not None
                    and user.is_active
                    and user.permissions.check_entity(player, POLICY_CONTROL)
                )
            require(original == (avr.input_func, avr.sound_mode))

            def resolve():
                current, target = self.binding()
                return current if target == player and current is avr else None

            def decoder_pending():
                current, target = self.binding(pending_only=True)
                return current is avr and target == player

            self.coordinator.audio_epoch = (
                getattr(self.coordinator, "audio_epoch", 0) + 1
            )
            try:
                async with asyncio.timeout(20):
                    await change(
                        resolve,
                        self.key,
                        option,
                        self.read_audio,
                        decoder_pending=decoder_pending,
                    )
            except HomeAssistantError:
                raise
            except Exception as err:
                raise HomeAssistantError(
                    "Audio change unconfirmed. Check the AVR before retrying."
                ) from err
            if self.key in FIELDS["Audyssey"]:
                # change only returns after a matching live read, including no-ops.
                raw = next(k for k, v in LABELS[self.key].items() if v == option)
                publish(self.coordinator, self.key, raw)
            else:
                if self.key == "mode":
                    self.coordinator.async_update_listeners()
                await self.coordinator.async_request_refresh()
            self.async_write_ha_state()
