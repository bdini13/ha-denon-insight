import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

from homeassistant.exceptions import HomeAssistantError


class Audio(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.avr = NS(
            dynamic_eq=False,
            power="ON",
            input_func="TV",
            sound_mode="STEREO",
            sound_mode_list=["STEREO", "PURE DIRECT", "DIRECT"],
            soundmode=NS(dialog_enhancer="Off", async_dialog_enhancer=AsyncMock()),
            telnet_healthy=True,
            async_set_multieq=AsyncMock(),
            async_set_dynamicvol=AsyncMock(),
        )
        self.avr.async_set_sound_mode = self.service = AsyncMock()
        self.avr.async_dynamic_eq_on = AsyncMock()
        self.read = AsyncMock()

    async def change(self, key, value):
        from custom_components.denon_insight.select import change

        await change(lambda: self.avr, key, value, self.read)

    async def test_modes(self):
        async def apply(mode):
            self.avr.sound_mode = mode

        self.service.side_effect = apply
        for mode in ["DIRECT", "PURE DIRECT", "STEREO"]:
            await self.change("mode", mode)
            self.service.assert_awaited_with(mode)
        await self.change("mode", "STEREO")
        self.assertEqual(self.service.await_count, 3)

    async def test_audyssey(self):
        for key, tag, before, want, code in [
            ("mult_eq", "MultEQ", "1", "Flat", "3"),
            ("dynamic_volume", "DynamicVolume", "4", "Light", "3"),
            ("dynamic_eq", "DynamicEQ", "2", "On", "1"),
        ]:
            self.read.side_effect = [
                f'<Audyssey><{tag} gray="0">{v}</{tag}></Audyssey>'
                for v in (before, code)
            ]
            await self.change(key, want)
        self.avr.async_set_multieq.assert_awaited_once_with("Flat")
        self.avr.async_set_dynamicvol.assert_awaited_once_with("Light")
        self.avr.async_dynamic_eq_on.assert_awaited_once_with()

    async def test_stale_native_eq_cannot_replace_web_preflight(self):
        self.avr.dynamic_eq = False
        self.read.return_value = (
            '<Audyssey><DynamicEQ gray="1">2</DynamicEQ></Audyssey>'
        )
        with self.assertRaises(HomeAssistantError):
            await self.change("dynamic_eq", "On")
        self.avr.async_dynamic_eq_on.assert_not_awaited()
        self.service.assert_not_awaited()

    async def test_fail_closed(self):
        for bad in [
            "<Audyssey/>",
            '<Audyssey><MultEQ gray="1">1</MultEQ></Audyssey>',
            '<Audyssey><MultEQ display="1">1</MultEQ></Audyssey>',
            "<Audyssey><MultEQ>99</MultEQ></Audyssey>",
        ]:
            self.read.return_value = bad
            with self.assertRaises(HomeAssistantError):
                await self.change("mult_eq", "Flat")

        async def switched():
            self.avr.input_func = "Phono"
            return "<Audyssey><MultEQ>1</MultEQ></Audyssey>"

        self.read.side_effect = switched
        with self.assertRaises(HomeAssistantError):
            await self.change("mult_eq", "Flat")
        self.avr.async_set_multieq.assert_not_awaited()

    async def test_dialog(self):
        async def apply(v):
            self.avr.soundmode.dialog_enhancer = v

        self.avr.soundmode.async_dialog_enhancer.side_effect = apply
        await self.change("dialog", "Low")
        self.avr.soundmode.dialog_enhancer = None
        with self.assertRaises(HomeAssistantError):
            await self.change("dialog", "High")
        self.avr.soundmode.async_dialog_enhancer.assert_awaited_once_with("Low")

    async def test_blocked(self):
        for key, value, mode, power in [
            ("mode", "AUTO", "STEREO", "ON"),
            ("mode", "DIRECT", "STEREO", "OFF"),
            ("dynamic_eq", "Off", "PURE DIRECT", "ON"),
            ("dialog", "Low", "DIRECT", "ON"),
        ]:
            self.avr.sound_mode, self.avr.power = mode, power
            with self.assertRaises(HomeAssistantError):
                await self.change(key, value)
        self.service.assert_not_awaited()
        self.read.assert_not_awaited()

    async def test_disabled_by_default(self):
        from custom_components.denon_insight import select

        entities = []
        entry = NS(
            entry_id="sample",
            runtime_data=NS(data={}, last_update_success=True),
            data={"host": "192.0.2.1", "model": "AVR-S770H"},
        )
        await select.async_setup_entry(NS(), entry, entities.extend)
        self.assertEqual(len(entities), 5)
        self.assertTrue(all(not e.entity_registry_enabled_default for e in entities))
        self.assertEqual(len({e.unique_id for e in entities}), 5)

    async def test_timeout_no_repeat(self):
        from unittest.mock import patch

        with (
            patch(
                "custom_components.denon_insight.select.asyncio.sleep", new=AsyncMock()
            ),
            self.assertRaises(HomeAssistantError),
        ):
            await self.change("mode", "DIRECT")
        self.service.assert_awaited_once()

    async def test_all_zone_stereo_must_not_be_disengaged(self):
        self.avr.sound_mode = "ALL ZONE STEREO"
        self.avr.sound_mode_list = ["DIRECT"]
        self.service.side_effect = AssertionError("would disengage all-zone playback")
        with self.assertRaises(HomeAssistantError):
            await self.change("mode", "DIRECT")
        self.service.assert_not_awaited()

    def test_model_binding(self):
        import asyncio
        from unittest.mock import Mock, patch

        from custom_components.denon_insight.select import AudioSelect

        host = self.avr.host = "192.0.2.1"
        self.avr.zone = "Main"
        native = NS(
            data={"host": host, "serial_number": "sample"},
            unique_id="native",
            runtime_data=self.avr,
        )
        hass = Mock()
        hass.config_entries.async_entries.return_value = [native]
        hass.states.get.return_value = NS(
            state="on", attributes={"source": "TV", "sound_mode": "STEREO"}
        )
        with patch("custom_components.denon_insight.select.er.async_get") as registry:
            registry.return_value.async_get_entity_id.return_value = "media_player.main"
            for model in ("AVR-S770H", "AVR-X3700H", "AVR-UNKNOWN"):
                entry = NS(
                    entry_id="test",
                    runtime_data=NS(),
                    data={"host": host, "model": model},
                )
                entity = AudioSelect(entry, "mode", asyncio.Lock())
                entity.hass = hass
                for reported in (
                    "AVR-S770H",
                    "AVR-X3700H",
                    "Denon AVR-S770H",
                    "Denon AVR-X3700H",
                    "Denon AVR-UNKNOWN",
                    "Denon Denon " + model,
                    "Other " + model,
                    model + "X",
                    "",
                    None,
                ):
                    with self.subTest(model=model, reported=reported):
                        self.avr.model_name = reported
                        valid = model != "AVR-UNKNOWN" and reported in (
                            model,
                            "Denon " + model,
                        )
                        expected = (
                            (self.avr, "media_player.main") if valid else (None, None)
                        )
                        self.assertEqual(entity.binding(), expected)

    async def test_direct_notifies_dependent_selector_before_refresh(self):
        import asyncio
        from unittest.mock import Mock, patch

        from homeassistant.core import Context

        from custom_components.denon_insight.select import AudioSelect

        availability = []
        coord = NS(
            last_update_success=True,
            data={"dynamic_eq": "1"},
            async_request_refresh=AsyncMock(),
        )
        entry = NS(entry_id="test", runtime_data=coord)
        lock = asyncio.Lock()
        mode = AudioSelect(entry, "mode", lock)
        eq = AudioSelect(entry, "dynamic_eq", lock)
        mode._context = Context()
        coord.async_update_listeners = Mock(
            side_effect=lambda: availability.append(
                (eq.available, coord.async_request_refresh.await_count)
            )
        )
        self.service.side_effect = lambda option: setattr(
            self.avr, "sound_mode", option
        )
        with (
            patch.object(
                AudioSelect, "binding", return_value=(self.avr, "media_player.main")
            ),
            patch.object(mode, "async_write_ha_state"),
        ):
            self.assertTrue(eq.available)
            await mode.async_select_option("DIRECT")
            self.assertEqual(availability, [(False, 0)])
            coord.async_request_refresh.assert_awaited_once()

    async def test_main_zone_binding_and_dispatch(self):
        from unittest.mock import Mock, patch

        from custom_components.denon_insight.select import async_setup_entry

        host = "192.0.2.1"
        self.avr.host = host
        self.avr.zone = "Main"
        self.avr.model_name = "AVR-X3700H"
        data = {"host": host, "model": self.avr.model_name}
        native = NS(
            data=data, unique_id="other", entry_id="sample", runtime_data=self.avr
        )
        entry = NS(
            entry_id="test",
            data=data,
            runtime_data=NS(
                last_update_success=True,
                async_request_refresh=AsyncMock(),
                async_update_listeners=Mock(),
            ),
        )
        hass = Mock()
        hass.config_entries.async_entries.return_value = [native]
        state = NS(state="on", attributes={"source": "TV", "sound_mode": "STEREO"})
        hass.states.get.return_value = state

        async def apply(mode):
            self.assertEqual(mode, "DIRECT")
            self.avr.sound_mode = state.attributes["sound_mode"] = "DIRECT"

        self.service.side_effect = apply
        hass.services.async_call = AsyncMock(
            side_effect=AssertionError("queued service")
        )
        items = []
        await async_setup_entry(hass, entry, items.extend)
        entity = items[0]
        entity.hass = hass
        with (
            patch("custom_components.denon_insight.select.er.async_get") as registry,
            patch.object(entity, "async_write_ha_state"),
        ):
            registry.return_value.async_get_entity_id.return_value = "media_player.main"
            entity._context = NS(user_id="limited")
            user = Mock(is_active=True)
            hass.auth.async_get_user = AsyncMock(return_value=user)
            user.permissions.check_entity.return_value = False
            with self.assertRaises(HomeAssistantError):
                await entity.async_select_option("DIRECT")
            self.service.assert_not_awaited()
            user.permissions.check_entity.return_value = True

            async def switch_during_auth(uid):
                self.avr.sound_mode = state.attributes["sound_mode"] = "ALL ZONE STEREO"
                return user

            hass.auth.async_get_user.side_effect = switch_during_auth
            with self.assertRaises(HomeAssistantError):
                await entity.async_select_option("DIRECT")
            self.service.assert_not_awaited()
            hass.auth.async_get_user.side_effect = None
            self.avr.sound_mode = state.attributes["sound_mode"] = "STEREO"
            await entity.async_select_option("DIRECT")
            registry.return_value.async_get_entity_id.assert_called_with(
                "media_player", "denonavr", "sample-Main"
            )
            self.assertEqual(entity.current_option, "DIRECT")
            self.avr.zone = "Zone2"
            self.assertFalse(entity.available)
            self.avr.zone = "Main"
            hass.config_entries.async_entries.return_value = [native, native]
            self.assertFalse(entity.available)
