"""Isolated HA script tests: no network or physical hardware."""

import tempfile
import unittest
from pathlib import Path

from homeassistant.components.blueprint.models import Blueprint, BlueprintInputs
from homeassistant.components.blueprint.schemas import BLUEPRINT_SCHEMA
from homeassistant.components.script.config import SCRIPT_ENTITY_SCHEMA
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.script import Script
from homeassistant.util.yaml import load_yaml_dict

AVR = "media_player.example_receiver"


class DynamicEQ(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.assertTrue(Path("blueprints/dynamic_eq.yaml").exists())
        self.hass = HomeAssistant(tempfile.gettempdir())
        self.calls = []
        self.change_source = False

        async def action(call):
            self.assertIn(AVR, call.data["entity_id"])
            self.calls.append(call.service)
            attrs = dict(self.hass.states.get(AVR).attributes)
            if self.change_source:
                attrs["source"] = "Other"
            if call.service == "set_dynamic_eq":
                attrs["dynamic_eq"] = call.data["dynamic_eq"]
            self.hass.states.async_set(AVR, "playing", attrs)

        for service in ["set_dynamic_eq", "update_audyssey"]:
            self.hass.services.async_register("denonavr", service, action)
        self.bp = Blueprint(
            load_yaml_dict("blueprints/dynamic_eq.yaml"),
            schema=BLUEPRINT_SCHEMA,
            expected_domain="script",
        )

    async def invoke(self, desired=True, current=False, mode="STEREO", state="playing"):
        self.calls.clear()
        self.hass.states.async_set(
            AVR, state, {"source": "Example", "dynamic_eq": current, "sound_mode": mode}
        )
        inputs = BlueprintInputs(
            self.bp,
            {
                "use_blueprint": {
                    "path": "dynamic_eq.yaml",
                    "input": {"receiver": AVR, "enabled": desired},
                }
            },
        )
        inputs.validate()
        cfg = SCRIPT_ENTITY_SCHEMA(inputs.async_substitute())
        await Script(self.hass, cfg["sequence"], "test", "script").async_run(
            context=Context()
        )

    async def test_change(self):
        for desired in [True, False]:
            await self.invoke(desired, not desired)
            self.assertEqual(
                self.calls, ["update_audyssey", "set_dynamic_eq", "update_audyssey"]
            )
            self.assertIs(self.hass.states.get(AVR).attributes["dynamic_eq"], desired)

    async def test_guards(self):
        for kw in [
            {"mode": "PURE DIRECT"},
            {"mode": "Direct"},
            {"state": "off"},
            {"state": "unavailable"},
            {"mode": None},
        ]:
            await self.invoke(**kw)
            self.assertEqual(self.calls, [])

    async def test_skip_after_refresh(self):
        for current in (True, None, "off"):
            await self.invoke(current=current)
            self.assertNotIn("set_dynamic_eq", self.calls)
        self.change_source = True
        await self.invoke()
        self.assertEqual(self.calls, ["update_audyssey"])
