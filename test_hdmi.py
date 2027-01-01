import unittest
from types import SimpleNamespace

from custom_components.denon_insight.client import decode
from custom_components.denon_insight.sensor import InsightSensor


class PathTests(unittest.TestCase):
    def sensor(self, key, value):
        entry = SimpleNamespace(
            runtime_data=SimpleNamespace(data={key: value}, last_update_success=True),
            entry_id="demo",
            data={"model": "AVR-S770H"},
            title="Demo",
        )
        return InsightSensor(entry, key)

    def test_pairs(self):
        for key in ("resolution", "hdr", "pixeldepth", "colorspace", "frlrate"):
            sensor = self.sensor(key, " A -> B ")
            self.assertEqual(
                sensor.extra_state_attributes,
                {"signal_input": "A", "signal_output": "B", "signal_differs": True},
            )
            self.assertEqual(sensor.native_value, " A -> B ")

    def test_realistic_xml(self):
        data = decode(
            "Information",
            b"<Information><Video><HDMISignalInfo><Resolution>1080p60 -&gt; 1080p60</Resolution><HDR>SDR -&gt; SDR</HDR></HDMISignalInfo></Video></Information>",
        )
        sensor = self.sensor("hdr", data["hdr"])
        self.assertFalse(sensor.extra_state_attributes["signal_differs"])
        sensor.coordinator.data["hdr"] = None
        self.assertIsNone(sensor.extra_state_attributes)

    def test_invalid(self):
        for v in [
            None,
            "",
            "0",
            "--- -> ---",
            "A ->",
            "A -> B -> C",
            "unknown -> B",
            "A -> unavailable",
        ]:
            self.assertIsNone(self.sensor("hdr", v).extra_state_attributes)
        self.assertIsNone(self.sensor("allm", "A -> B").extra_state_attributes)
