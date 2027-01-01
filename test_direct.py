"""Run the optional blueprint in HA with a synthetic service, never an AVR."""

import tempfile
import unittest
from pathlib import Path

from homeassistant.components.blueprint.models import Blueprint, BlueprintInputs
from homeassistant.components.blueprint.schemas import BLUEPRINT_SCHEMA
from homeassistant.components.script.config import SCRIPT_ENTITY_SCHEMA
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.script import Script
from homeassistant.util.yaml import load_yaml_dict

ENTITY = "media_player.example_receiver"


class Direct(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hass = HomeAssistant(tempfile.gettempdir())
        self.calls = []

        async def record(call):
            self.calls.append(dict(call.data))
            self.hass.states.async_set(
                ENTITY, "playing", {"sound_mode": call.data["sound_mode"]}
            )

        self.hass.services.async_register("media_player", "select_sound_mode", record)
        self.assertTrue(Path("blueprints/direct.yaml").exists())
        self.bp = Blueprint(
            load_yaml_dict("blueprints/direct.yaml"),
            schema=BLUEPRINT_SCHEMA,
            expected_domain="script",
        )

    async def invoke(self, mode, state="playing", current="STEREO", options=None):
        self.hass.states.async_set(
            ENTITY,
            state,
            {
                "sound_mode": current,
                "sound_mode_list": options
                if options is not None
                else ["DIRECT", "PURE DIRECT", "STEREO"],
            },
        )
        inputs = BlueprintInputs(
            self.bp,
            {
                "use_blueprint": {
                    "path": "direct.yaml",
                    "input": {"receiver": ENTITY, "listening_mode": mode},
                }
            },
        )
        inputs.validate()
        cfg = SCRIPT_ENTITY_SCHEMA(inputs.async_substitute())
        await Script(self.hass, cfg["sequence"], "test", "script").async_run(
            context=Context()
        )

    async def test_modes(self):
        for mode in ("DIRECT", "PURE DIRECT", "STEREO"):
            self.calls.clear()
            await self.invoke(mode, current="AUTO")
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(self.calls[0]["sound_mode"], mode)
            self.assertIn(ENTITY, self.calls[0]["entity_id"])

    async def test_no_wake(self):
        for state in ("off", "unavailable", "unknown", "standby"):
            await self.invoke("DIRECT", state)
        self.assertFalse(self.calls)

    async def test_skip(self):
        await self.invoke("DIRECT", current="DIRECT")
        await self.invoke("DIRECT", options=[])
        await self.invoke("OTHER", options=["OTHER"])
        self.assertFalse(self.calls)
