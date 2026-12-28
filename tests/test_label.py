"""Verify the actual print pipeline with synthetic credentials only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "tools/mobile")] + sys.path):
    try:
        import label
        import pypdfium2 as pdfium
        import zxingcpp
    except ImportError:
        label = None


@unittest.skipUnless(label, "Install the label and PDF verification dependencies")
class PrintTests(unittest.TestCase):
    def decode(self, path):
        with pdfium.PdfDocument(path) as doc:
            page = doc[0]
            self.assertAlmostEqual(page.get_width() * 25.4 / 72, 210, places=1)
            bitmap = page.render(scale=300/72)
            codes = zxingcpp.read_barcodes(bitmap.to_pil())
            self.assertEqual(len(codes), 1)
            return codes[0].text

    def test_label_and_private_card_are_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cert = b"synthetic-label-fixture"
            pin = hashlib.sha256(cert).hexdigest().upper()
            (root / "device.der").write_bytes(cert)
            ssid = "BrewGuard-" + pin[:6]
            config = root / "wifi-ap.json"
            config.write_text(json.dumps(dict(mode="ap", ssid=ssid, password="lab-only:001;test")))
            label.render(root)
            self.assertEqual(self.decode(root / "BrewGuard-label.pdf"), "BREWGUARD:1:" + pin)
            with self.assertRaises(FileExistsError):
                label.render(root)
            label.render(root, True)
            self.assertEqual(self.decode(root / "BrewGuard-WiFi-private.pdf"),
                             "WIFI:T:WPA;S:" + ssid + r";P:lab-only\:001\;test;;")
            (root / "device.der").write_bytes(b"wrong board")
            with self.assertRaises(ValueError):
                label.render(root)
