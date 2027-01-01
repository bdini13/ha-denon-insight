import unittest

from custom_components.denon_insight.client import decode, routes, validate


class Tests(unittest.TestCase):
    def test_delay(self):
        self.assertEqual(routes("AVR-S770H")["AudioDelay"], ("option", 8))
        self.assertEqual(routes("AVR-X3700H")["AudioDelay"], ("audio", 6))
        with self.assertRaises(ValueError):
            routes("other")

    def test_host(self):
        for host in [
            "localhost",
            "example.org",
            "https://example.org",
            "127.0.0.1",
            "169.254.0.1",
        ]:
            with self.assertRaises(ValueError):
                validate(host)

    def test_no_signal(self):
        d = decode(
            "Information",
            b"<Information><Audio><SoundMode>Direct</SoundMode></Audio><Video><HDMISignalInfo><Resolution>--- -> ---</Resolution><ALLM>0</ALLM></HDMISignalInfo></Video></Information>",
        )
        self.assertEqual(d["sound_mode"], "Direct")
        self.assertIsNone(d["resolution"])
        self.assertIsNone(d["allm"])

    def test_zero(self):
        self.assertEqual(
            decode("AudioDelay", b"<AudioDelay><Adjust>0</Adjust></AudioDelay>")[
                "delay"
            ],
            "0",
        )

    def test_root(self):
        with self.assertRaises(ValueError):
            decode("AudioDelay", b"<html/>")

    def test_hidden(self):
        self.assertIsNone(
            decode(
                "Audyssey",
                b'<Audyssey><AudysseyLFC display="1">0</AudysseyLFC></Audyssey>',
            )["lfc"]
        )
