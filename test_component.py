import unittest

from custom_components.denon_insight import config_flow, sensor
from custom_components.denon_insight.client import FIELDS


class Component(unittest.TestCase):
    def test_entities(self):
        keys = [key for group in FIELDS.values() for key in group]
        self.assertEqual(len(set(keys)), 54)
        self.assertEqual(sensor.DOMAIN, config_flow.DOMAIN)
        self.assertEqual(sensor.DOMAIN, "denon_insight")
