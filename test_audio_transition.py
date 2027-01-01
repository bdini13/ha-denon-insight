"""Audyssey readback during a decoder change, without receiver traffic."""

import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

from homeassistant.exceptions import HomeAssistantError

from custom_components.denon_insight.select import change

PCM = ("DTS SURROUND", "MULTI CH IN")
ATMOS = ("DOLBY DIGITAL", "DOLBY ATMOS")
OFF = '<Audyssey><DynamicEQ gray="0">2</DynamicEQ></Audyssey>'
ON = '<Audyssey><DynamicEQ gray="0">1</DynamicEQ></Audyssey>'


class Transition(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.avr = NS(
            input_func="HDMI",
            power="ON",
            async_dynamic_eq_on=AsyncMock(),
            async_dynamic_eq_off=AsyncMock(),
        )
        self.mode(PCM)
        self.read = AsyncMock(side_effect=[OFF, ON])

    def mode(self, pair):
        self.avr.sound_mode, self.avr.sound_mode_raw = pair

    async def run_eq(self, value="On"):
        await change(lambda: self.avr, "dynamic_eq", value, self.read)

    async def test_delayed_player_state(self):
        import asyncio
        from unittest.mock import Mock

        from homeassistant.core import Context

        from custom_components.denon_insight.select import AudioSelect

        host = self.avr.host = "10.0.0.1"
        self.avr.zone = "Main"
        self.avr.model_name = "Denon AVR-X3700H"
        data = {"model": "AVR-X3700H", "host": host}
        entry = NS(
            entry_id="test",
            data=data,
            runtime_data=NS(
                data={"dynamic_eq": "2"},
                last_update_success=True,
                async_request_refresh=AsyncMock(),
                async_update_listeners=Mock(),
                audio_versions={},
            ),
        )
        entity = AudioSelect(entry, "dynamic_eq", asyncio.Lock())
        entity._context = Context()
        h = entity.hass = Mock()
        h.config_entries.async_entries.return_value = [
            NS(data=data, entry_id="native", runtime_data=self.avr)
        ]
        attrs = {"source": "HDMI", "sound_mode": PCM[0], "sound_mode_raw": PCM[1]}
        h.states.get.return_value = NS(state="on", attributes=attrs)
        self.avr.async_dynamic_eq_on.side_effect = lambda: self.mode(ATMOS)

        async def sync(delay):
            attrs.update(sound_mode=ATMOS[0], sound_mode_raw=ATMOS[1])

        with (
            patch("custom_components.denon_insight.select.er.async_get") as reg,
            patch("custom_components.denon_insight.select.async_get_clientsession"),
            patch(
                "custom_components.denon_insight.select.Receiver._read",
                new=AsyncMock(side_effect=[OFF.encode(), ON.encode()]),
            ) as web,
            patch(
                "custom_components.denon_insight.select.asyncio.sleep",
                new=AsyncMock(side_effect=sync),
            ) as wait,
            patch.object(entity, "async_write_ha_state"),
        ):
            reg.return_value.async_get_entity_id.return_value = "media_player.test"
            await entity.async_select_option("On")
            entry.runtime_data.async_request_refresh.assert_not_awaited()
            self.assertEqual(entity.current_option, "On")
            entry.runtime_data.async_update_listeners.assert_called_once()
            wait.assert_awaited_once()
            self.assertEqual(web.await_count, 2)
            self.avr.async_dynamic_eq_on.assert_awaited_once()

    async def test_timeout_after_apply_uses_read_not_retry(self):
        self.avr.async_dynamic_eq_on.side_effect = TimeoutError
        await self.run_eq()
        self.avr.async_dynamic_eq_on.assert_awaited_once()
        self.assertEqual(self.read.await_count, 2)

    async def test_old_snapshot_cannot_revert_new_confirmation(self):
        from unittest.mock import Mock

        from custom_components import denon_insight as di
        from custom_components.denon_insight.select import publish

        coord = NS(
            audio_versions={},
            data={"dynamic_eq": "2"},
            async_config_entry_first_refresh=AsyncMock(),
            async_update_listeners=Mock(),
        )

        async def snapshot(model):
            publish(coord, "dynamic_eq", "1")
            return {"dynamic_eq": "2", "main_power": "On"}

        hass = NS(config_entries=NS(async_forward_entry_setups=AsyncMock()))
        entry = NS(data={"model": "AVR-X3700H", "host": "10.0.0.1"})
        with (
            patch.object(di, "DataUpdateCoordinator", return_value=coord) as make,
            patch.object(di, "async_get_clientsession"),
            patch.object(di, "Receiver") as receiver,
        ):
            receiver.return_value.snapshot.side_effect = snapshot
            await di.async_setup_entry(hass, entry)
            result = await make.call_args.kwargs["update_method"]()
            self.assertEqual(result, {"dynamic_eq": "1", "main_power": "On"})

    async def test_sync_audio_does_not_rebind_after_unload_during_read(self):
        import asyncio
        from unittest.mock import Mock

        from custom_components.denon_insight.select import AudioSelect

        coord = NS(
            last_update_success=True,
            audio_epoch=0,
            data={},
            audio_versions={},
            async_update_listeners=Mock(),
        )
        entity = AudioSelect(
            NS(entry_id="test", runtime_data=coord), "dynamic_eq", asyncio.Lock()
        )
        coord.audio_watchers = {entity: None}
        entity.hass = Mock()

        async def unload():
            coord.audio_watchers.pop(entity)
            entity.hass = None
            return ON

        with (
            patch.object(
                entity, "binding", return_value=(self.avr, "media_player.test")
            ) as bind,
            patch.object(entity, "read_audio", side_effect=unload) as read,
        ):
            await entity.sync_audio(None)
            coord.audio_watchers[entity] = None  # A queued callback without hass.
            await entity.sync_audio(None)
            bind.assert_called_once()
            read.assert_awaited_once()
            coord.async_update_listeners.assert_not_called()

    async def test_remote_eq_sync_ignores_old_snapshot_and_never_writes(self):
        import asyncio
        from unittest.mock import Mock

        from custom_components.denon_insight.select import AudioSelect

        coord = NS(
            audio_versions={},
            data={"dynamic_eq": "1"},
            last_update_success=True,
            async_update_listeners=Mock(),
        )
        entity = AudioSelect(
            NS(entry_id="test", runtime_data=coord), "dynamic_eq", asyncio.Lock()
        )
        entity.hass = Mock()
        coord.audio_epoch = 0
        coord.audio_watchers = {entity: None}
        with (
            patch.object(
                entity, "binding", return_value=(self.avr, "media_player.test")
            ),
            patch.object(entity, "read_audio", new=AsyncMock(return_value=OFF)) as web,
        ):
            await entity.sync_audio(None)
            self.assertEqual(entity.current_option, "Off")
            self.avr.async_dynamic_eq_off.assert_not_awaited()
            async with entity.lock:
                await entity.sync_audio(None)
            web.assert_awaited_once()

            async def stale():
                coord.audio_epoch += 1
                return ON

            web.side_effect = stale
            await entity.sync_audio(None)
            self.assertEqual(entity.current_option, "Off")
            web.side_effect = TimeoutError
            await entity.sync_audio(None)
            self.assertIsNone(entity.current_option)

    async def test_pcm_to_atmos_after_write(self):
        self.avr.async_dynamic_eq_on.side_effect = lambda: self.mode(ATMOS)
        await self.run_eq()
        self.avr.async_dynamic_eq_on.assert_awaited_once()
        self.assertEqual(self.read.await_count, 2)

    async def test_atmos_to_pcm_during_readback(self):
        self.mode(ATMOS)

        async def read():
            if self.read.await_count == 1:
                return ON
            self.mode(PCM)
            return OFF

        self.read.side_effect = read
        await self.run_eq("Off")
        self.avr.async_dynamic_eq_off.assert_awaited_once()
        self.assertEqual(self.read.await_count, 3)

    async def test_matching_sample_spanning_transition_is_discarded(self):
        async def read():
            if self.read.await_count == 2:
                self.mode(ATMOS)
                return ON
            return OFF

        self.read.side_effect = read
        with (
            patch(
                "custom_components.denon_insight.select.asyncio.sleep", new=AsyncMock()
            ),
            self.assertRaisesRegex(HomeAssistantError, "unconfirmed"),
        ):
            await self.run_eq()
        self.assertGreater(self.read.await_count, 2)
        self.avr.async_dynamic_eq_on.assert_awaited_once()

    async def test_pending_timeout_and_binding_loss(self):
        for lost in (False, True):
            with self.subTest(lost=lost):
                self.mode(PCM)
                self.avr.async_dynamic_eq_on.reset_mock()
                self.avr.async_dynamic_eq_on.side_effect = lambda: self.mode(ATMOS)
                self.read.reset_mock()
                self.read.side_effect = [OFF]
                with (
                    patch(
                        "custom_components.denon_insight.select.asyncio.sleep",
                        new=AsyncMock(),
                    ) as wait,
                    self.assertRaises(HomeAssistantError),
                ):
                    await change(
                        lambda lost=lost: (
                            None if lost and wait.await_count else self.avr
                        ),
                        "dynamic_eq",
                        "On",
                        self.read,
                        decoder_pending=lambda lost=lost: (
                            not lost or not wait.await_count
                        ),
                    )
                self.assertEqual(wait.await_count, 1 if lost else 40)
                self.read.assert_awaited_once()
                self.avr.async_dynamic_eq_on.assert_awaited_once()

    async def test_transition_before_write_rejected(self):
        async def read():
            self.mode(ATMOS)
            return OFF

        self.read.side_effect = read
        with self.assertRaises(HomeAssistantError):
            await self.run_eq()
        self.avr.async_dynamic_eq_on.assert_not_awaited()

    async def test_changed_source_during_verification_rejected(self):
        async def read():
            if self.read.await_count == 1:
                return OFF
            self.avr.input_func = "Phono"
            self.mode(ATMOS)
            return ON

        self.read.side_effect = read
        with self.assertRaises(HomeAssistantError):
            await self.run_eq()
        self.avr.async_dynamic_eq_on.assert_awaited_once()

    async def test_unsafe_transitions_rejected(self):
        for mode in ("DIRECT", "PURE DIRECT", "ALL ZONE STEREO", "unknown", "STEREO"):
            with self.subTest(mode=mode):
                self.mode(PCM)
                self.read.side_effect = [OFF, ON]
                self.avr.async_dynamic_eq_on.side_effect = lambda m=mode: self.mode(
                    (m, m)
                )
                with self.assertRaises(HomeAssistantError):
                    await self.run_eq()

    async def test_unconfirmed_transition_never_retries_write(self):
        self.avr.async_dynamic_eq_on.side_effect = lambda: self.mode(ATMOS)
        self.read.side_effect = None
        self.read.return_value = OFF
        with (
            patch(
                "custom_components.denon_insight.select.asyncio.sleep", new=AsyncMock()
            ),
            self.assertRaisesRegex(HomeAssistantError, "unconfirmed"),
        ):
            await self.run_eq()
        self.avr.async_dynamic_eq_on.assert_awaited_once()
