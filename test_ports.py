import unittest

from custom_components.denon_insight.client import decode


class Ports(unittest.TestCase):
    def test_model_map(self):
        for label in ["4(8K)", "4"]:
            data = decode(
                "InputAssign",
                f'<InputAssign><Source index="2"><Name>Private</Name><HDMI>6</HDMI><Digital>3</Digital><Analog>1</Analog></Source><SelectionList><HDMI><List><Item index="6">{label}</Item></List></HDMI><Digital><List><Item index="3">OPT1</Item></List></Digital><Analog><List><Item index="1">-</Item></List></Analog></SelectionList></InputAssign>'.encode(),
            )
            self.assertEqual(data["hdmi_ports"], "2:" + label)
            self.assertEqual(data["digital_ports"], "2:OPT1")
            self.assertEqual(data["analog_ports"], "2:-")
            self.assertNotIn("Private", str(data))
            self.assertEqual(data["hdmi_assignment_codes"], "2:6")

    def test_untrusted(self):
        for items in [
            "",
            '<Item index="3">Private</Item>',
            '<Item index="3">1</Item><Item index="3">2</Item>',
        ]:
            data = decode(
                "InputAssign",
                f'<InputAssign><Source index="1"><HDMI>3</HDMI></Source><SelectionList><HDMI><List>{items}</List></HDMI></SelectionList></InputAssign>'.encode(),
            )
            self.assertIsNone(data["hdmi_ports"])

    def test_osd(self):
        data = decode(
            "OnScreenDisplay",
            b"<OnScreenDisplay><Volume>1</Volume><Info>0</Info><NowPlaying>2</NowPlaying></OnScreenDisplay>",
        )
        self.assertEqual(data["osd_info"], "0")
        self.assertIsNone(data["osd_wide"])
        self.assertEqual(
            decode("ScreenSaver", b"<ScreenSaver>0</ScreenSaver>")["screen_saver"], "0"
        )
