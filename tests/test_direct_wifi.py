"""Radio doubles for the optional RP2 access point and host provisioning."""
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "firmware"), str(ROOT / "tools/mobile")] + sys.path):
    import wireless
    try:
        import provision
    except ImportError:
        provision = None


class DirectWiFiTests(unittest.TestCase):
    def setUp(self):
        self.ap, self.sta = Mock(), Mock()
        self.sta.active.return_value = True
        self.enabled = False
        self.ap.active.side_effect = self.ap_active
        self.ap.config.return_value = wireless.WPA2_AES
        self.ap.ifconfig.return_value = ("192.168.4.1",)
        factory = Mock(IF_STA=0, IF_AP=1, side_effect=[self.sta, self.ap])
        self.network = SimpleNamespace(WLAN=factory, hostname=Mock())
        self.config = dict(mode="ap", host="brewguard", ssid="BrewGuard-ABCD12",
                           password="example-test-only")

    def ap_active(self, enabled=None):
        if enabled is not None:
            self.enabled = enabled
        return self.enabled

    def service(self, direct):
        service = wireless.Wireless.__new__(wireless.Wireless)
        service.api, service.context = Mock(), Mock()
        service.config, service.direct = self.config, direct
        service.listener = service.retry = None
        service.wlan = wireless.start_wifi(self.network, self.config)
        return service

    def test_hotspot_never_joins_another_network(self):
        radio = self.service(True)
        self.sta.active.assert_called_with(False)
        self.ap.config.assert_any_call(ssid=self.config["ssid"], key=self.config["password"],
                                       security=0x00400004)
        self.ap.active.assert_any_call(True)
        self.assertTrue(self.enabled)
        self.ap.isconnected.return_value = False
        with patch.object(wireless, "Listener") as listener:
            radio.poll()
            listener.assert_called_once_with(radio.api, radio.context, "192.168.4.1")
            radio.close()
            self.assertIsNone(radio.listener)
            radio.poll()
            self.assertEqual(listener.call_count, 2)
        self.ap.connect.assert_not_called()
        self.sta.connect.assert_not_called()
        self.ap.isconnected.assert_not_called()

    def test_ap_loss_retries_with_same_private_config_and_backoff(self):
        radio = self.service(True)
        radio.network = self.network
        radio.api.now.return_value = 10
        radio.api.diff.side_effect = lambda a, b: a - b
        self.enabled = False
        with patch.object(wireless, "start_wifi", return_value=self.ap) as restart:
            radio.poll()
            radio.api.now.return_value = 30009
            radio.poll()
            restart.assert_not_called()
            radio.api.now.return_value = 30010
            radio.poll()
            restart.assert_called_once_with(self.network, self.config)
        self.sta.connect.assert_not_called()

    def test_legacy_config_still_joins_station(self):
        del self.config["mode"]
        self.enabled = True
        self.sta.active.return_value = False
        self.sta.isconnected.return_value = False
        radio = self.service(False)
        radio.poll()
        self.ap.active.assert_called_with(False)
        self.sta.connect.assert_called_once_with(self.config["ssid"], self.config["password"])

    def test_reject_bad_config_without_starting_radio(self):
        self.sta.active.return_value = False
        for changes in (dict(mode="auto"), dict(password=""), dict(password="x"*64),
                        dict(password="not enough"), dict(ssid="ä"*17)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                wireless.start_wifi(SimpleNamespace(
                    WLAN=Mock(IF_STA=0, IF_AP=1, side_effect=[self.sta, self.ap]),
                    hostname=Mock()), dict(self.config, **changes))
        self.ap.config.assert_not_called()
        self.assertFalse(self.enabled)

    def test_security_downgrade_disables_ap(self):
        self.ap.config.side_effect = [None, wireless.WPA2_AES, 0]
        with self.assertRaises(OSError):
            self.service(True)
        self.ap.active.assert_called_with(False)


@unittest.skipUnless(provision, "Install cryptography for provisioning tests")
class ProvisionTests(unittest.TestCase):
    def test_private_identity_reuse_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "device"
            with patch.object(sys, "argv", ["provision", str(root)]), patch("builtins.input",
                    return_value="lab"), patch("getpass.getpass", return_value="old-password"), \
                    patch("sys.stdout", new=io.StringIO()):
                provision.main()
            original = {f.name: f.read_bytes() for f in root.iterdir()}
            text = io.StringIO()
            with patch.object(sys, "argv", ["provision", str(root), "--ap"]), \
                    patch("builtins.input", side_effect=AssertionError), \
                    patch("getpass.getpass", return_value="private-test-password"), \
                    patch("sys.stdout", new=text), patch("sys.stderr", new=io.StringIO()):
                provision.main()
                with self.assertRaises(SystemExit):
                    provision.main()
            config = json.loads((root / "wifi-ap.json").read_text())
            self.assertEqual(config["mode"], "ap")
            self.assertTrue(config["ssid"].startswith("BrewGuard-"))
            self.assertNotIn(config["password"], text.getvalue())
            for name, data in original.items():
                self.assertEqual((root / name).read_bytes(), data)

    def test_new_hotspot_requires_no_home_ssid(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "device"
            with patch.object(sys, "argv", ["provision", str(root), "--ap"]), \
                    patch("builtins.input", side_effect=AssertionError), \
                    patch("getpass.getpass", return_value="private-test-password"), \
                    patch("sys.stdout", new=io.StringIO()):
                provision.main()
            self.assertEqual({f.name for f in root.iterdir()},
                             {"device.key", "device.der", "wifi-ap.json"})
