"""Offline control acceptance. No network or live receiver writes."""

import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, call, patch

import aiohttp
from homeassistant.exceptions import HomeAssistantError

from custom_components.denon_insight.select import change

LIGHT = "<Audyssey><DynamicVolume>3</DynamicVolume></Audyssey>"
OFF = LIGHT.replace("3", "4")


class PassiveCLI(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.args = NS(
            ha="10.0.0.1", host="10.0.0.2", model="AVR-S770H", prefix="sensor.test_"
        )
        self.enterContext(patch.dict(os.environ, HASS_TOKEN="private"))
        session = self.enterContext(patch("acceptance.aiohttp.ClientSession"))
        client = session.return_value
        client.__aenter__.return_value = client
        self.reply = client.get.return_value.__aenter__.return_value
        self.reply.status = 200
        self.receiver = self.enterContext(
            patch("acceptance.Receiver", autospec=True)
        ).return_value
        self.receiver.identify.return_value = self.args.model
        self.receiver._discovery.return_value = b"<rx/>"
        self.receiver._read.side_effect = [
            b"<listGlobals><MainZone><Power>1</Power></MainZone></listGlobals>",
            LIGHT.encode(),
        ]

    async def assert_sanitized(self):
        from acceptance import main

        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.assertNotEqual(await main(self.args), 0)
        self.assertIn("failed", output.getvalue().lower())
        for detail in ("private", "10.0.0.", "Traceback"):
            self.assertNotIn(detail, output.getvalue())

    async def test_network_failure(self):
        self.receiver.identify.side_effect = aiohttp.ClientError("private 10.0.0.2")
        await self.assert_sanitized()

    async def test_invalid_xml(self):
        self.receiver._discovery.return_value = b"<private>"
        await self.assert_sanitized()

    async def test_malformed_ha_state(self):
        self.reply.json.return_value = [
            {
                "entity_id": "sensor.test_dynamic_volume",
                "state": "3",
                "attributes": "private",
            }
        ]
        await self.assert_sanitized()
        self.reply.json.assert_awaited_once()


class Acceptance(unittest.IsolatedAsyncioTestCase):
    def test_passive_checks(self):
        from acceptance import compare

        state: dict = {
            "state": "Stereo",
            "attributes": {"available_modes": ["Stereo", "Direct"]},
        }
        expected = {"available_sound_modes": ("Stereo", ("Stereo", "Direct"))}

        def result():
            return compare({"available_sound_modes": state}, "", expected)[
                "available_sound_modes"
            ]

        self.assertEqual(result(), "MATCH")
        state["attributes"]["available_modes"].pop()
        self.assertEqual(result(), "DIFF")
        state["attributes"]["restored"] = True
        self.assertEqual(result(), "NO DATA")

    def test_audyssey_requires_known_code_and_label(self):
        from acceptance import compare

        for key, label in (
            ("dynamic_eq", "On"),
            ("dynamic_volume", "Heavy"),
            ("mult_eq", "Reference"),
        ):
            for code, attrs, status in (
                ("1", {"setting_label": label}, "MATCH"),
                ("1", {}, "DIFF"),
                ("1", {"setting_label": "Off"}, "DIFF"),
                ("99", {}, "NO DATA"),
            ):
                with self.subTest(key=key, code=code, attrs=attrs):
                    state = {"state": code, "attributes": attrs}
                    self.assertEqual(
                        compare({key: state}, "", {key: code})[key], status
                    )

    async def test_all_selector_options(self):
        from custom_components.denon_insight.client import PROFILES
        from custom_components.denon_insight.select import OPTIONS

        tags = {
            "dynamic_eq": "DynamicEQ",
            "mult_eq": "MultEQ",
            "dynamic_volume": "DynamicVolume",
        }
        codes = {
            "dynamic_eq": ["On", "Off"],
            "mult_eq": ["Reference", "L/R Bypass", "Flat", "Off"],
            "dynamic_volume": ["Heavy", "Medium", "Light", "Off"],
        }
        for model in PROFILES:
            for key, choices in OPTIONS.items():
                for i, target in enumerate(choices):
                    with self.subTest(model=model, key=key, target=target):
                        await self.exercise_option(
                            model, key, choices[i - 1], target, tags, codes, OPTIONS
                        )

    async def exercise_option(self, model, key, initial, target, tags, codes, options):
        values = [initial]

        def apply(value):
            values.append(value)
            if key == "mode":
                avr.sound_mode = value
            if key == "dialog":
                avr.soundmode.dialog_enhancer = value

        def xml():
            tag = tags[key]
            code = codes[key].index(values[-1]) + 1
            return f'<Audyssey><{tag} display="3" gray="0">{code}</{tag}></Audyssey>'

        avr = NS(
            model_name=model,
            power="ON",
            input_func="HDMI",
            sound_mode=initial if key == "mode" else "STEREO",
            sound_mode_list=options["mode"],
            telnet_healthy=True,
            soundmode=NS(
                dialog_enhancer=initial,
                async_dialog_enhancer=AsyncMock(side_effect=apply),
            ),
            async_set_sound_mode=AsyncMock(side_effect=apply),
            async_set_dynamicvol=AsyncMock(side_effect=apply),
            async_set_multieq=AsyncMock(side_effect=apply),
            async_dynamic_eq_on=AsyncMock(side_effect=lambda: apply("On")),
            async_dynamic_eq_off=AsyncMock(side_effect=lambda: apply("Off")),
        )
        for desired in (target, target, initial):
            await change(lambda: avr, key, desired, AsyncMock(side_effect=xml))
        self.assertEqual(values, [initial, target, initial])

    def setUp(self):
        self.avr = NS(
            input_func="HDMI",
            power="ON",
            sound_mode="DOLBY DIGITAL",
            sound_mode_raw="DOLBY ATMOS",
            async_set_dynamicvol=AsyncMock(),
        )
        self.write = self.avr.async_set_dynamicvol
        self.read = AsyncMock()
        self.sleep = self.enterContext(
            patch(
                "custom_components.denon_insight.select.asyncio.sleep", new=AsyncMock()
            )
        )

    async def restore(self):
        await change(lambda: self.avr, "dynamic_volume", "Off", self.read)

    async def test_transport_diagnostics(self):
        for phase, replies in [
            ("before", [ValueError("private")]),
            ("after", [LIGHT, ValueError("private")]),
        ]:
            self.read.side_effect = replies
            with self.assertRaisesRegex(
                HomeAssistantError, phase + " dispatch"
            ) as failure:
                await self.restore()
            self.assertNotIn("private", str(failure.exception))
        self.write.assert_awaited_once_with("Off")

    async def test_binding_replaced_during_preflight_retry(self):
        replacement = NS(**vars(self.avr))
        self.read.side_effect = [TimeoutError, LIGHT, OFF]
        self.sleep.side_effect = lambda delay: setattr(self, "avr", replacement)
        with self.assertRaises(HomeAssistantError):
            await self.restore()
        self.assertIs(self.avr, replacement)
        self.read.assert_awaited_once()
        self.write.assert_not_awaited()

    async def test_binding_replaced_during_confirmation(self):
        replacement = NS(**vars(self.avr))

        def read():
            if self.read.await_count == 1:
                return LIGHT
            self.avr = replacement
            return OFF

        self.read.side_effect = read
        with self.assertRaises(HomeAssistantError):
            await self.restore()
        self.assertIs(self.avr, replacement)
        self.assertEqual(self.read.await_count, 2)
        self.write.assert_awaited_once_with("Off")

    async def test_preflight_timeout(self):
        self.read.side_effect = [TimeoutError, LIGHT, OFF]
        await self.restore()
        self.write.assert_awaited_once_with("Off")

    async def test_preflight_exhausted(self):
        self.read.side_effect = TimeoutError
        with self.assertRaisesRegex(HomeAssistantError, "before dispatch"):
            await self.restore()
        self.assertEqual(self.read.await_count, 2)
        self.write.assert_not_awaited()

    async def test_readback_timeout(self):
        self.read.side_effect = [LIGHT, TimeoutError, OFF]
        await self.restore()
        self.write.assert_awaited_once_with("Off")

    async def test_readback_exhausted(self):
        self.read.side_effect = [LIGHT, TimeoutError, TimeoutError]
        with self.assertRaisesRegex(HomeAssistantError, "after dispatch"):
            await self.restore()
        self.write.assert_awaited_once_with("Off")

    async def test_drift_within_family(self):
        async def drift():
            self.avr.sound_mode_raw = "DOLBY AUDIO-DSUR"
            return LIGHT

        self.read.side_effect = drift
        with self.assertRaises(HomeAssistantError):
            await self.restore()
        self.write.assert_not_awaited()

    async def test_drift_during_timeout(self):
        async def drift():
            self.avr.input_func = "Other"
            raise TimeoutError

        self.read.side_effect = drift
        with self.assertRaises(HomeAssistantError):
            await self.restore()
        self.read.assert_awaited_once()
        self.write.assert_not_awaited()

    async def test_ack_lost(self):
        self.read.side_effect = [LIGHT, LIGHT, OFF]
        self.write.side_effect = TimeoutError
        await self.restore()
        self.write.assert_awaited_once_with("Off")

    async def test_round_trip(self):
        self.read.side_effect = [OFF, LIGHT, LIGHT, OFF, OFF]
        await change(lambda: self.avr, "dynamic_volume", "Light", self.read)
        await self.restore()
        await self.restore()
        self.assertEqual(self.write.await_args_list, [call("Light"), call("Off")])
