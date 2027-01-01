import unittest

from custom_components.denon_insight.client import FIELDS, PROFILES, decode, routes


class Settings(unittest.TestCase):
    def test_trim(self):
        data = decode(
            "SubwooferLevelAdjust",
            b'<SubwooferLevelAdjust><SubwooferLevel1>-10</SubwooferLevel1><SubwooferLevel2 display="2"/></SubwooferLevelAdjust>',
        )
        self.assertEqual(data, {"subwoofer_1_raw": "-10", "subwoofer_2_raw": None})

    def test_hdmi_privacy(self):
        data = decode(
            "HDMISetup",
            b"<HDMISetup><ARC>0</ARC><PassThroughSource><List><HDMI1>Custom name</HDMI1></List></PassThroughSource></HDMISetup>",
        )
        self.assertEqual(data["arc"], "0")
        self.assertNotIn("Custom name", str(data))

    def test_standby(self):
        data = decode(
            "ECO", b"<ECO><AutoStandby><MainZone>2</MainZone></AutoStandby></ECO>"
        )
        self.assertEqual(data["auto_standby"], "2")
        self.assertIsNone(data["zone_2_auto_standby"])

    def test_routes(self):
        for model in PROFILES:
            self.assertEqual(routes(model)["Restorer"], ("audio", 5))
            self.assertEqual(set(routes(model)), set(FIELDS))
