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
            wait.assert_awaited_once()
            self.assertEqual(web.await_count, 2)
            self.avr.async_dynamic_eq_on.assert_awaited_once()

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
