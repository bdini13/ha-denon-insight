import unittest

from custom_components.denon_insight.client import decode, routes


class VideoMenu(unittest.TestCase):
    def test_separate_menus(self):
        for model in ("AVR-S770H", "AVR-X3700H"):
            self.assertEqual(routes(model).get("VideoMenu"), ("video", 1))
        body = b"<listSetupMenu><HDCPSetup>3</HDCPSetup><PictureAdjust>2</PictureAdjust><HDMIScaler>1</HDMIScaler><TVFormat>0</TVFormat><Unknown>3</Unknown><Bass>3</Bass></listSetupMenu>"
        self.assertEqual(
            decode("VideoMenu", body),
            {
                "video_available": "HDCPSetup",
                "video_disabled": "PictureAdjust",
                "video_unavailable": "HDMIScaler",
            },
        )
        self.assertEqual(decode("listSetupMenu", body)["speaker_available"], "Bass")
        with self.assertRaises(ValueError):
            decode("VideoMenu", b"<VideoMenu/>")
