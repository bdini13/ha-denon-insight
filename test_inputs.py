import unittest

from custom_components.denon_insight.client import decode


class InputTests(unittest.TestCase):
    def test_maps(self):
        d = decode(
            "InputAssign",
            b'<InputAssign><Contents><HDMI>3</HDMI></Contents><Source index="10"><Name>Custom</Name><HDMI>0</HDMI></Source><Source index="2"><HDMI>3</HDMI><Digital display="1">5</Digital></Source></InputAssign>',
        )
        self.assertEqual(d["hdmi_assignment_codes"], "2:3, 10:0")
        self.assertIsNone(d["digital_assignment_codes"])
        self.assertNotIn("Custom", str(d))

    def test_visibility(self):
        d = decode(
            "HideSources",
            b'<HideSources><Source index="3" display="2"><Hide>7</Hide></Source><Source index="4"><Hide>Custom</Hide></Source><Source index="label"><Hide>1</Hide></Source></HideSources>',
        )
        self.assertEqual(d, {"source_visibility_codes": "3:7"})

    def test_duplicate(self):
        self.assertIsNone(
            decode(
                "HideSources",
                b'<HideSources><Source index="2"><Hide>1</Hide></Source><Source index="2"><Hide>2</Hide></Source></HideSources>',
            )["source_visibility_codes"]
        )

    def test_trim(self):
        self.assertEqual(
            decode(
                "SourceLevels",
                b"<SourceLevels><SourceLevel>0</SourceLevel></SourceLevels>",
            ),
            {"source_level_raw": "0"},
        )
