import unittest
from unittest.mock import AsyncMock, patch

from custom_components.denon_insight import client, sensor

REPLY = b"""<rx><cmd><name>GetInputSignal</name><list><param name="inputsiga1" control="2">C</param><param name="inputsigb1" control="1">SL</param></list></cmd><cmd><name>GetActiveSpeaker</name><list><param name="activespa1" control="2">TML</param><param name="activespb1" control="2">SW</param></list></cmd><cmd><name>GetSoundModeList</name><list><param name="genrelist" control="2">1</param><list><value><listno>1</listno><dispname>Stereo</dispname><selected>0</selected></value><value><listno>2</listno><dispname>Dolby Atmos</dispname><selected>1</selected></value></list></list></cmd></rx>"""


class Discovery(unittest.IsolatedAsyncioTestCase):
    async def test_snapshot(self):
        avr = client.Receiver(object(), "10.0.0.1")
        get = AsyncMock(
            return_value=b"<listGlobals><MainZone><Power>1</Power></MainZone></listGlobals>"
        )
        post = AsyncMock(return_value=REPLY)
        with (
            patch.object(
                client, "routes", return_value={"listGlobals": ("globals", 4)}
            ),
            patch.object(avr, "_read", get),
            patch.object(avr, "_discovery", post, create=True),
        ):
            data = await avr.snapshot("AVR-S770H")
            self.assertEqual(data.get("input_channels"), ("C",))
            self.assertEqual(data["active_speakers"], ("TML", "SW"))
            self.assertEqual(
                data["available_sound_modes"],
                ("Dolby Atmos", ("Stereo", "Dolby Atmos")),
            )
            post.assert_awaited_once()
            post.side_effect = TimeoutError
            self.assertIsNone((await avr.snapshot("AVR-X3700H"))["active_speakers"])
            get.return_value = (
                b"<listGlobals><MainZone><Power>3</Power></MainZone></listGlobals>"
            )
            self.assertIsNone((await avr.snapshot("AVR-S770H"))["input_channels"])
            self.assertEqual(post.await_count, 2)

    def test_sensor_data(self):
        from types import SimpleNamespace

        data = client.decode_discovery(client.parse(REPLY))
        for key, state, attrs in [
            ("input_channels", "C", {"channels": ["C"]}),
            ("active_speakers", "TML, SW", {"channels": ["TML", "SW"]}),
            (
                "available_sound_modes",
                "Dolby Atmos",
                {"available_modes": ["Stereo", "Dolby Atmos"]},
            ),
        ]:
            obj = sensor.InsightSensor(
                SimpleNamespace(
                    runtime_data=SimpleNamespace(data=data),
                    title="AVR",
                    entry_id="test",
                    data={"model": "AVR-S770H"},
                ),
                key,
            )
            self.assertEqual(obj.native_value, state)
            self.assertEqual(obj.extra_state_attributes, attrs)
            data[key] = None
            self.assertIsNone(obj.extra_state_attributes)

    def test_bad_genre(self):
        for replacement in [b"", b"9", b"1<error/>", b"1</param><error/><param>"]:
            with self.subTest(replacement=replacement):
                bad = REPLY.replace(
                    b">1</param><list>", b">" + replacement + b"</param><list>"
                )
                data = client.decode_discovery(client.parse(bad))
                self.assertIsNone(data["available_sound_modes"])
                self.assertEqual(data["input_channels"], ("C",))

    def test_ambiguous(self):
        for bad in [
            REPLY.replace(b"no>2", b"no>1"),
            REPLY.replace(b"selected>0", b"selected>1"),
            REPLY.replace(b"selected>1", b"selected>0"),
            REPLY.replace(b"Dolby Atmos", b"x" * 256),
        ]:
            data = client.decode_discovery(client.parse(bad))
            self.assertIsNone(data["available_sound_modes"])
            self.assertEqual(data["input_channels"], ("C",))
        for bad in [
            REPLY.replace(b"activespa1", b"activespb1"),
            REPLY.replace(b"TML", b"bad"),
            REPLY.replace(b"SW", b"TML"),
        ]:
            self.assertIsNone(
                client.decode_discovery(client.parse(bad))["active_speakers"]
            )

    async def test_fixed_read(self):
        from unittest.mock import MagicMock

        session = MagicMock()
        response = session.post.return_value.__aenter__.return_value
        response.status = 200

        async def chunks(size):
            yield REPLY

        response.content.iter_chunked = chunks
        self.assertEqual(await client.Receiver(session, "10.0.0.1")._discovery(), REPLY)
        session.post.assert_called_once()
        args, kwargs = session.post.call_args
        self.assertEqual(args, ("http://10.0.0.1:8080/goform/AppCommand0300.xml",))
        self.assertFalse(kwargs["allow_redirects"])
        self.assertEqual(
            [x.findtext("name") for x in client.parse(kwargs["data"])],
            ["GetInputSignal", "GetActiveSpeaker", "GetSoundModeList"],
        )
