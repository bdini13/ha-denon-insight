"""Local packaging contracts, not a HACS catalog submission."""

import json
import unittest
from pathlib import Path

from PIL import Image


class Distribution(unittest.TestCase):
    def test_source_install(self):
        path = Path("hacs.json")
        self.assertTrue(path.is_file())
        metadata = json.loads(path.read_text())
        self.assertFalse(metadata.get("zip_release", False))
        self.assertFalse(metadata.get("content_in_root", False))
        manifests = list(Path("custom_components").glob("*/manifest.json"))
        self.assertEqual(len(manifests), 1)
        manifest = json.loads(manifests[0].read_text())
        self.assertEqual(metadata["name"], manifest["name"])
        self.assertEqual(manifest["domain"], manifests[0].parent.name)
        for key in ("version", "documentation", "issue_tracker", "codeowners"):
            self.assertTrue(manifest[key])
        self.assertTrue(metadata["render_readme"])
        self.assertTrue(Path("README.md").is_file())

    def test_icon(self):
        icon = Path("custom_components/denon_insight/brand/icon.png")
        self.assertTrue(icon.is_file())
        with Image.open(icon) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (256, 256))
            self.assertEqual(image.mode, "RGBA")
            image.verify()
