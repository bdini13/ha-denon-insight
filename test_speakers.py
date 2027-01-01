import unittest

from custom_components.denon_insight.client import decode


class SpeakerTests(unittest.TestCase):
    def test_states(self):
        d = decode(
            "listSetupMenu",
            b"<listSetupMenu><DiracLiveSetup>1</DiracLiveSetup><SpeakerLayout>3</SpeakerLayout><Bass>2</Bass><AdvancedSetup>4</AdvancedSetup><Extra>3</Extra></listSetupMenu>",
        )
        self.assertEqual(
            d,
            {
                "speaker_available": "SpeakerLayout",
                "speaker_disabled": "Bass",
                "speaker_unavailable": "DiracLiveSetup",
            },
        )

    def test_empty(self):
        self.assertIsNone(
            decode("listSetupMenu", b"<listSetupMenu/>")["speaker_available"]
        )

    def test_distances(self):
        d = decode(
            "Distances",
            b'<Distances><List><Speaker index="2">0</Speaker><Speaker index="4" display="1">100</Speaker></List><DolbySpeakerSetup><Speaker index="0">80</Speaker></DolbySpeakerSetup></Distances>',
        )
        self.assertEqual(d["distance_map_raw"], "2: 0")

    def test_eq(self):
        d = decode(
            "GraphicEQ",
            b"<GraphicEQ><Headphone><Enable>1</Enable></Headphone><Enable>2</Enable></GraphicEQ>",
        )
        self.assertEqual(d["graphic_eq"], "Off")
        self.assertEqual(d["headphone_eq"], "On")
        self.assertIsNone(
            decode("GraphicEQ", b"<GraphicEQ><Enable>9</Enable></GraphicEQ>")[
                "graphic_eq"
            ]
        )
