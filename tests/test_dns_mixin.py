import copy
import unittest

from dbus_next.errors import DBusError
from dbus_next.signature import Variant

from airctl.dbus.constants import (
    DOT_MODE_DEFAULT,
    DOT_MODE_OPPORTUNISTIC,
    DOT_MODE_STRICT,
)
from airctl.dbus.network_manager.dns import DnsMixin
from airctl.dns_options import ipv4_to_u32, ipv6_to_bytes


class FakeDnsManager(DnsMixin):
    def __init__(
        self,
        *,
        plugin_mode: str = "systemd-resolved",
        nm_version: tuple[int, ...] = (1, 46),
        settings: dict | None = None,
        active: bool = True,
        secrets: dict | None = None,
        fail_reapply_once: bool = False,
        update_error: Exception | None = None,
    ):
        self.plugin_mode = plugin_mode
        self.nm_version = nm_version
        self.active = active
        self.secrets = secrets
        self.fail_reapply_once = fail_reapply_once
        self.update_error = update_error
        self.updated_settings = None
        self.reapply_calls = 0
        self.settings = copy.deepcopy(
            settings
            or {
                "connection": {
                    "id": Variant("s", "HomeWiFi"),
                    "type": Variant("s", "802-11-wireless"),
                },
                "802-11-wireless": {"ssid": Variant("ay", b"HomeWiFi")},
                "802-11-wireless-security": {"key-mgmt": Variant("s", "wpa-psk")},
                "ipv4": {"method": Variant("s", "auto")},
                "ipv6": {"method": Variant("s", "auto")},
            }
        )

    async def start(self):
        return None

    async def version(self) -> tuple[int, ...]:
        return self.nm_version

    async def dns_plugin_mode(self) -> str:
        return self.plugin_mode

    async def dns_manager_info(self) -> dict:
        return {
            "mode": self.plugin_mode,
            "rc_manager": "symlink",
            "configuration": [{"interface": "wlan0", "nameservers": ["1.1.1.1"]}],
        }

    async def _resolve_dns_target(self, connection_name: str | None = None):
        if self.active:
            return "/conn/1", copy.deepcopy(self.settings), "/active/1", "/dev/1"
        return "/conn/1", copy.deepcopy(self.settings), None, None

    async def _device_interface_name(self, device_path: str | None):
        return "wlan0" if device_path else None

    async def _fetch_wifi_secrets(self, profile_path: str, settings: dict):
        return copy.deepcopy(self.secrets)

    async def _update_profile(self, profile_path: str, settings: dict):
        if self.update_error is not None:
            raise self.update_error
        self.updated_settings = copy.deepcopy(settings)
        self.settings = copy.deepcopy(settings)

    async def _reapply_device(self, device_path: str, updated_settings: dict) -> bool:
        self.reapply_calls += 1
        self.reapplied_settings = copy.deepcopy(updated_settings)
        if self.fail_reapply_once and self.reapply_calls == 1:
            self.reapply_calls += 1
        return True


class DnsMixinTest(unittest.IsolatedAsyncioTestCase):
    async def test_set_dns_writes_wire_formats_and_preserves_secrets(self):
        manager = FakeDnsManager(
            secrets={"802-11-wireless-security": {"psk": Variant("s", "supersecret")}}
        )
        result = await manager.set_dns(
            ["94.140.14.14", "94.140.15.15"],
            ["2a10:50c0::ad1:ff"],
            dot=DOT_MODE_STRICT,
            dot_hostname="dns.adguard-dns.com",
            dns_priority=-1,
        )

        self.assertTrue(result["success"])
        self.assertTrue(result["reapplied"])
        self.assertTrue(result["used_dot_uri"])

        updated = manager.updated_settings
        self.assertNotIn("dns", updated["ipv4"])
        self.assertNotIn("dns", updated["ipv6"])
        self.assertEqual(updated["ipv4"]["ignore-auto-dns"].value, True)
        self.assertEqual(updated["ipv4"]["dns-priority"].value, -1)
        self.assertEqual(updated["connection"]["dns-over-tls"].value, DOT_MODE_STRICT)
        self.assertEqual(
            updated["ipv4"]["dns-data"].value,
            [
                "dns+tls://94.140.14.14#dns.adguard-dns.com",
                "dns+tls://94.140.15.15#dns.adguard-dns.com",
            ],
        )
        self.assertEqual(
            updated["ipv6"]["dns-data"].value,
            ["dns+tls://[2a10:50c0::ad1:ff]#dns.adguard-dns.com"],
        )
        self.assertEqual(updated["802-11-wireless-security"]["psk"].value, "supersecret")
        self.assertIsNotNone(manager.reapplied_settings)

    async def test_set_dns_plain_writes_legacy_wire_formats(self):
        manager = FakeDnsManager()
        result = await manager.set_dns(
            ["94.140.14.14", "94.140.15.15"],
            ["2a10:50c0::ad1:ff"],
            dns_priority=-1,
        )
        self.assertTrue(result["success"])
        updated = manager.updated_settings
        self.assertEqual(
            updated["ipv4"]["dns"].value,
            [ipv4_to_u32("94.140.14.14"), ipv4_to_u32("94.140.15.15")],
        )
        self.assertEqual(
            updated["ipv6"]["dns"].value,
            [ipv6_to_bytes("2a10:50c0::ad1:ff")],
        )

    async def test_dot_fails_without_systemd_resolved_and_writes_nothing(self):
        manager = FakeDnsManager(plugin_mode="default")
        with self.assertRaises(RuntimeError) as context:
            await manager.set_dns(["1.1.1.1"], dot=DOT_MODE_OPPORTUNISTIC)

        self.assertIn("systemd-resolved", str(context.exception))
        self.assertIsNone(manager.updated_settings)

    async def test_skips_disabled_ipv6_method(self):
        manager = FakeDnsManager(
            settings={
                "connection": {"id": Variant("s", "HomeWiFi")},
                "ipv4": {"method": Variant("s", "auto")},
                "ipv6": {"method": Variant("s", "disabled")},
            }
        )
        await manager.set_dns(["1.1.1.1"], ["2606:4700:4700::1111"])
        self.assertIn("dns", manager.updated_settings["ipv4"])
        self.assertNotIn("dns", manager.updated_settings["ipv6"])

    async def test_reset_dns_restores_automatic(self):
        manager = FakeDnsManager(
            settings={
                "connection": {
                    "id": Variant("s", "HomeWiFi"),
                    "dns-over-tls": Variant("i", DOT_MODE_STRICT),
                },
                "ipv4": {
                    "method": Variant("s", "auto"),
                    "dns": Variant("au", [ipv4_to_u32("1.1.1.1")]),
                    "dns-data": Variant("as", ["dns+tls://1.1.1.1#one.one.one.one"]),
                    "dns-priority": Variant("i", -1),
                    "ignore-auto-dns": Variant("b", True),
                },
                "ipv6": {"method": Variant("s", "auto")},
            }
        )
        result = await manager.reset_dns()
        self.assertTrue(result["success"])
        updated = manager.updated_settings
        self.assertNotIn("dns", updated["ipv4"])
        self.assertNotIn("dns-data", updated["ipv4"])
        self.assertNotIn("dns-priority", updated["ipv4"])
        self.assertEqual(updated["ipv4"]["ignore-auto-dns"].value, False)
        self.assertEqual(updated["connection"]["dns-over-tls"].value, DOT_MODE_DEFAULT)

    async def test_permission_error_formatted_readably(self):
        manager = FakeDnsManager(
            update_error=DBusError(
                "org.freedesktop.NetworkManager.PermissionDenied",
                "User is not authorized to perform this operation",
            )
        )
        result = await manager.set_dns(["1.1.1.1"])
        self.assertFalse(result["success"])
        self.assertIn("settings.modify.system", result["message"])

    async def test_reapply_device_merges_sections_and_retries_on_version_mismatch(self):
        class FakeDevice:
            def __init__(self):
                self.attempts = 0
                self.last_reapplied = None

            async def call_get_applied_connection(self, _flags):
                return (
                    {
                        "connection": {"id": Variant("s", "HomeWiFi")},
                        "ipv4": {"method": Variant("s", "auto")},
                        "802-11-wireless": {"mode": Variant("s", "infrastructure")},
                    },
                    self.attempts + 1,
                )

            async def call_reapply(self, connection, _version_id, _flags):
                self.attempts += 1
                self.last_reapplied = connection
                if self.attempts == 1:
                    raise DBusError(
                        "org.freedesktop.NetworkManager.Device.Failed",
                        "version id mismatch",
                    )

        class FakeDBus:
            def __init__(self, device):
                self.device = device

            async def interface(self, _service, _path, _iface):
                return self.device

        device = FakeDevice()
        mixin = DnsMixin()
        mixin.dbus = FakeDBus(device)

        new_ipv4 = {
            "method": Variant("s", "auto"),
            "dns-data": Variant("as", ["dns+tls://1.1.1.1#one.one.one.one"]),
        }
        result = await mixin._reapply_device("/dev/1", {"ipv4": new_ipv4})
        self.assertTrue(result)
        self.assertEqual(device.attempts, 2)
        self.assertEqual(device.last_reapplied["ipv4"], new_ipv4)
        self.assertIn("802-11-wireless", device.last_reapplied)


if __name__ == "__main__":
    unittest.main()
