NM_SERVICE = "org.freedesktop.NetworkManager"

NM_PATH = "/org/freedesktop/NetworkManager"
NM_SETTINGS_PATH = "/org/freedesktop/NetworkManager/Settings"
DNS_MANAGER_PATH = "/org/freedesktop/NetworkManager/DnsManager"

NM_INTERFACE = "org.freedesktop.NetworkManager"

DNS_MANAGER_INTERFACE = "org.freedesktop.NetworkManager.DnsManager"

DEVICE_INTERFACE = "org.freedesktop.NetworkManager.Device"

WIRELESS_INTERFACE = "org.freedesktop.NetworkManager.Device.Wireless"

WIRED_INTERFACE = "org.freedesktop.NetworkManager.Device.Wired"

ACCESS_POINT_INTERFACE = "org.freedesktop.NetworkManager.AccessPoint"

SETTINGS_INTERFACE = "org.freedesktop.NetworkManager.Settings"

CONNECTION_INTERFACE = "org.freedesktop.NetworkManager.Settings.Connection"

ACTIVE_CONNECTION_INTERFACE = "org.freedesktop.NetworkManager.Connection.Active"

IP4_CONFIG_INTERFACE = "org.freedesktop.NetworkManager.IP4Config"

IP6_CONFIG_INTERFACE = "org.freedesktop.NetworkManager.IP6Config"

DHCP4_CONFIG_INTERFACE = "org.freedesktop.NetworkManager.DHCP4Config"

PROPERTIES_INTERFACE = "org.freedesktop.DBus.Properties"

DEVICE_TYPE_ETHERNET = 1
DEVICE_TYPE_WIFI = 2

ACTIVE_CONNECTION_STATE_ACTIVATING = 1
ACTIVE_CONNECTION_STATE_ACTIVATED = 2
ACTIVE_CONNECTION_STATE_DEACTIVATING = 3
ACTIVE_CONNECTION_STATE_DEACTIVATED = 4

AP_FLAG_PRIVACY = 0x1

AP_SEC_KEY_MGMT_PSK = 0x100
AP_SEC_KEY_MGMT_802_1X = 0x200
AP_SEC_KEY_MGMT_SAE = 0x400
AP_SEC_KEY_MGMT_OWE = 0x800

DEVICE_STATE_NAMES = {
    0: "unknown",
    10: "unmanaged",
    20: "unavailable",
    30: "disconnected",
    40: "prepare",
    50: "config",
    60: "need-auth",
    70: "ip-config",
    80: "ip-check",
    90: "secondaries",
    100: "activated",
    110: "deactivating",
    120: "failed",
}

DOT_MODE_DEFAULT = -1
DOT_MODE_OFF = 0
DOT_MODE_OPPORTUNISTIC = 1
DOT_MODE_STRICT = 2

DOT_MODE_LABELS = {
    DOT_MODE_DEFAULT: "default",
    DOT_MODE_OFF: "off",
    DOT_MODE_OPPORTUNISTIC: "automatic",
    DOT_MODE_STRICT: "strict",
}

DNS_URI_VERSION = (1, 42)
DNS_SKIP_IPV4_METHODS = ("disabled", "link-local", "shared")
DNS_SKIP_IPV6_METHODS = ("ignore", "disabled", "link-local")

DNS_PRESETS = {
    "adguard": {
        "label": "AdGuard DNS",
        "description": "Blocks ads and trackers",
        "ipv4": ["94.140.14.14", "94.140.15.15"],
        "ipv6": ["2a10:50c0::ad1:ff", "2a10:50c0::ad2:ff"],
        "dot_hostname": "dns.adguard-dns.com",
    },
    "adguard-family": {
        "label": "AdGuard Family",
        "description": "Blocks ads, trackers, and adult content",
        "ipv4": ["94.140.14.15", "94.140.15.16"],
        "ipv6": ["2a10:50c0::bad1:ff", "2a10:50c0::bad2:ff"],
        "dot_hostname": "family.adguard-dns.com",
    },
    "adguard-unfiltered": {
        "label": "AdGuard Unfiltered",
        "description": "No filtering",
        "ipv4": ["94.140.14.140", "94.140.14.141"],
        "ipv6": ["2a10:50c0::1:ff", "2a10:50c0::2:ff"],
        "dot_hostname": "unfiltered.adguard-dns.com",
    },
    "cloudflare": {
        "label": "Cloudflare",
        "description": "Fast privacy-focused DNS",
        "ipv4": ["1.1.1.1", "1.0.0.1"],
        "ipv6": ["2606:4700:4700::1111", "2606:4700:4700::1001"],
        "dot_hostname": "one.one.one.one",
    },
    "quad9": {
        "label": "Quad9",
        "description": "Blocks malware and phishing",
        "ipv4": ["9.9.9.9", "149.112.112.112"],
        "ipv6": ["2620:fe::fe", "2620:fe::9"],
        "dot_hostname": "dns.quad9.net",
    },
    "google": {
        "label": "Google Public DNS",
        "description": "Reliable global DNS",
        "ipv4": ["8.8.8.8", "8.8.4.4"],
        "ipv6": ["2001:4860:4860::8888", "2001:4860:4860::8844"],
        "dot_hostname": "dns.google",
    },
}
