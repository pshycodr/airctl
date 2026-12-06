import unittest

from airctl.dbus.constants import (
    DNS_PRESETS,
    DOT_MODE_DEFAULT,
    DOT_MODE_OFF,
    DOT_MODE_OPPORTUNISTIC,
    DOT_MODE_STRICT,
)
from airctl.dns_options import (
    bytes_to_ipv6,
    dot_mode_from_name,
    extract_dns_entry,
    find_preset_for_hostname,
    find_preset_for_servers,
    format_dns_uri,
    ipv4_to_u32,
    ipv6_to_bytes,
    parse_dns_priority,
    resolve_dns_target,
    u32_to_ipv4,
    validate_dns_servers,
    validate_dot_hostname,
    validate_search_domains,
)


class DnsOptionsTest(unittest.TestCase):
    def test_ipv4_round_trip(self):
        for address in ("1.1.1.1", "94.140.14.14", "8.8.8.8"):
            self.assertEqual(u32_to_ipv4(ipv4_to_u32(address)), address)

    def test_ipv6_round_trip(self):
        for address in ("2a10:50c0::ad1:ff", "2606:4700:4700::1111"):
            raw = ipv6_to_bytes(address)
            self.assertEqual(len(raw), 16)
            self.assertEqual(bytes_to_ipv6(raw), address)

    def test_validate_rejects_loopback_and_link_local(self):
        with self.assertRaises(ValueError):
            validate_dns_servers(["127.0.0.1"])
        with self.assertRaises(ValueError):
            validate_dns_servers(["fe80::1"])

    def test_validate_allows_local_when_explicit(self):
        v4, v6 = validate_dns_servers(["127.0.0.1", "fe80::1"], allow_local=True)
        self.assertEqual(v4, ["127.0.0.1"])
        self.assertEqual(v6, ["fe80::1"])

    def test_validate_splits_v4_and_v6(self):
        v4, v6 = validate_dns_servers("1.1.1.1, 2606:4700:4700::1111 1.0.0.1")
        self.assertEqual(v4, ["1.1.1.1", "1.0.0.1"])
        self.assertEqual(v6, ["2606:4700:4700::1111"])

    def test_validate_dot_hostname(self):
        self.assertEqual(validate_dot_hostname("Family.AdGuard-DNS.com."), "family.adguard-dns.com")
        with self.assertRaises(ValueError):
            validate_dot_hostname("localhost")
        with self.assertRaises(ValueError):
            validate_dot_hostname("bad host.com")

    def test_validate_search_domains(self):
        self.assertEqual(
            validate_search_domains("home.arpa, LAN.LOCAL"),
            ["home.arpa", "lan.local"],
        )
        with self.assertRaises(ValueError):
            validate_search_domains("invalid_domain!")

    def test_parse_dns_priority(self):
        self.assertIsNone(parse_dns_priority(None))
        self.assertIsNone(parse_dns_priority(""))
        self.assertEqual(parse_dns_priority("-1"), -1)
        with self.assertRaises(ValueError):
            parse_dns_priority("abc")

    def test_dot_mode_from_name(self):
        self.assertEqual(dot_mode_from_name("default"), DOT_MODE_DEFAULT)
        self.assertEqual(dot_mode_from_name("off"), DOT_MODE_OFF)
        self.assertEqual(dot_mode_from_name("automatic"), DOT_MODE_OPPORTUNISTIC)
        self.assertEqual(dot_mode_from_name("strict"), DOT_MODE_STRICT)
        with self.assertRaises(ValueError):
            dot_mode_from_name("invalid")

    def test_dns_uri_format_and_extract(self):
        v4_uri = format_dns_uri("1.1.1.1", "one.one.one.one")
        self.assertEqual(v4_uri, "dns+tls://1.1.1.1#one.one.one.one")
        self.assertEqual(extract_dns_entry(v4_uri), ("1.1.1.1", "one.one.one.one"))

        v6_uri = format_dns_uri("2606:4700:4700::1111", "one.one.one.one")
        self.assertEqual(v6_uri, "dns+tls://[2606:4700:4700::1111]#one.one.one.one")
        self.assertEqual(
            extract_dns_entry(v6_uri),
            ("2606:4700:4700::1111", "one.one.one.one"),
        )

    def test_resolve_dns_target_preset(self):
        target = resolve_dns_target("adguard")
        self.assertEqual(target["preset"], "adguard")
        self.assertEqual(target["ipv4"], DNS_PRESETS["adguard"]["ipv4"])
        self.assertEqual(target["dot_hostname"], "dns.adguard-dns.com")

    def test_find_preset_helpers(self):
        key, preset = find_preset_for_hostname("family.adguard-dns.com")
        self.assertEqual(key, "adguard-family")
        self.assertIsNotNone(preset)
        self.assertEqual(find_preset_for_servers(["1.1.1.1", "1.0.0.1"]), "cloudflare")


if __name__ == "__main__":
    unittest.main()
