"""Timing tests use a manual clock and no receiver connections."""

import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

from custom_components.denon_insight import sensor


class Live(unittest.IsolatedAsyncioTestCase):
    async def test_retry_critical_timeout_only_once(self):
        from custom_components.denon_insight import client

        avr = client.Receiver(None, "10.0.0.1")
        with (
            patch.object(
                client, "routes", return_value={"listGlobals": ("globals", 4)}
            ),
            patch.object(avr, "_read", new=AsyncMock()) as read,
        ):
            read.side_effect = [
                TimeoutError,
                b"<listGlobals><MainZone><Power>1</Power></MainZone></listGlobals>",
            ]
            result = await avr.snapshot("AVR-X3700H")
            self.assertEqual(result["main_power"], "On")
            self.assertEqual(read.await_count, 2)
            for error, count in [(TimeoutError, 2), (ValueError, 1)]:
                read.reset_mock()
                read.side_effect = error
                with self.assertRaises(error):
                    await avr.snapshot("AVR-X3700H")
                self.assertEqual(read.await_count, count)

    async def test_native_identity_and_cleanup(self):
        host = "10.0.0.1"
        data = {"model": "AVR-X3700H", "host": host}
        entity = sensor.ModeSensor(NS(entry_id="test", data=data), True)
        entity.hass = Mock()
        entity.async_write_ha_state = Mock()
        avr = NS(zone="Main", host=host, model_name="Denon AVR-X3700H")
        native = NS(data={"host": host}, entry_id="native", runtime_data=avr)
        entries = entity.hass.config_entries.async_entries
        entries.return_value = [native]
        entity.hass.states.get.return_value = NS(
            state="on", attributes={"source": "TV", "sound_mode_raw": "STEREO"}
        )
        with (
            patch.object(sensor.er, "async_get") as registry,
            patch.object(sensor, "async_track_state_change_event") as track,
            patch.object(sensor, "async_call_later") as later,
        ):
            registry.return_value.async_get_entity_id.return_value = "media_player.demo"
            entity.bind()
            registry.return_value.async_get_entity_id.assert_called_once_with(
                "media_player", "denonavr", "native-Main"
            )
            entries.return_value = [native, native]
            entity.bind()
            track.return_value.assert_called_once()
            later.return_value.assert_called_once()
            entries.return_value = [native]
            avr.zone = "Zone2"
            self.assertIsNone(entity.lookup())
            avr.zone = "Main"
            avr.model_name = "AVR-S770H"
            self.assertIsNone(entity.lookup())
            avr.model_name = "AVR-X3700H"
            entity.bind()
            entity.close()
            later.call_args.args[2](None)
            self.assertIsNone(entity.native_value)

    async def test_filter(self):
        entry = NS(
            entry_id="test",
            data={"model": "AVR-X3700H", "host": "10.0.0.1"},
            runtime_data=NS(),
            title="AVR",
        )
        sensors = []
        await sensor.async_setup_entry(None, entry, sensors.extend)
        self.assertEqual(len(sensors), 70)
        raw, stable = sensors[-2:]
        calls = []

        def later(hass, seconds, cb):
            self.assertEqual(seconds, 3)
            cancel = Mock()
            calls.append((cb, cancel))
            return cancel

        with patch.object(sensor, "async_call_later", side_effect=later):
            for entity in (raw, stable):
                entity.hass = Mock()
                entity.async_write_ha_state = Mock()

            def send(mode, source="TV", power="on"):
                for entity in (raw, stable):
                    entity.hass.states.get.return_value = NS(
                        state=power,
                        attributes={"source": source, "sound_mode_raw": mode},
                    )
                    entity.player = "media_player.test"
                    entity.observe()

            send("MULTI CH IN")
            self.assertIsNone(stable.native_value)
            calls[-1][0](None)
            send("DOLBY ATMOS")
            self.assertEqual(raw.native_value, "DOLBY ATMOS")
            self.assertEqual(stable.native_value, "MULTI CH IN")
            stale, cancel = calls[-1]
            send("MULTI CH IN")
            cancel.assert_called_once()
            stale(None)
            self.assertEqual(stable.native_value, "MULTI CH IN")
            send("DOLBY ATMOS")
            count = len(calls)
            send("DOLBY ATMOS")
            self.assertEqual(count, len(calls))
            calls[-1][0](None)
            self.assertEqual(stable.native_value, "DOLBY ATMOS")
            send("STEREO", "CD")
            self.assertIsNone(stable.native_value)
            send("STEREO", "CD", "off")
            calls[-1][0](None)
            self.assertIsNone(stable.native_value)
            self.assertIsNone(raw.native_value)
