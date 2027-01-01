import unittest
from types import SimpleNamespace

from custom_components.denon_insight.sensor import InsightSensor


class LabelTests(unittest.TestCase):
    def sensor(self, key, value):
        coordinator = SimpleNamespace(data={key: value}, last_update_success=True)
        entry = SimpleNamespace(
            runtime_data=coordinator,
            entry_id="sample",
            data={"model": "AVR-S770H"},
            title="Example",
        )
        return InsightSensor(entry, key)

    def test_codes_are_field_specific(self):
        for key, label in [
            ("dynamic_volume", "Heavy"),
            ("restorer", "Off"),
            ("dynamic_eq", "On"),
            ("mult_eq", "Reference"),
            ("auto_standby", "60 min"),
            ("zone_2_auto_standby", "8 hours"),
        ]:
            sensor = self.sensor(key, "1")
            self.assertEqual(sensor.native_value, "1")
            self.assertEqual(sensor.extra_state_attributes, {"setting_label": label})

    def test_zero(self):
        self.assertEqual(
            self.sensor("reference_offset", "0").extra_state_attributes,
            {"setting_label": "0 dB"},
        )

    def test_unknown_absent(self):
        for key, v in [("lfc", None), ("eco", "999"), ("sound_mode", "1")]:
            self.assertFalse(self.sensor(key, v).extra_state_attributes)
