import ipaddress
import re
import sys

from airctl.dbus.constants import (
    DNS_PRESETS,
    DOT_MODE_DEFAULT,
    DOT_MODE_LABELS,
    DOT_MODE_OFF,
    DOT_MODE_OPPORTUNISTIC,
    DOT_MODE_STRICT,
)

HOSTNAME_LABEL_PATTERN = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$")
DOT_MODE_NAMES = {
    "default": DOT_MODE_DEFAULT,
    "reset": DOT_MODE_DEFAULT,
    "off": DOT_MODE_OFF,
    "no": DOT_MODE_OFF,
    "auto": DOT_MODE_OPPORTUNISTIC,
    "automatic": DOT_MODE_OPPORTUNISTIC,
    "opportunistic": DOT_MODE_OPPORTUNISTIC,
    "strict": DOT_MODE_STRICT,
    "yes": DOT_MODE_STRICT,
}


def ipv4_to_u32(address: str) -> int:
    parsed = ipaddress.IPv4Address(address)
    return int.from_bytes(parsed.packed, sys.byteorder)


def u32_to_ipv4(value: int) -> str:
    packed = int(value).to_bytes(4, sys.byteorder)
    return str(ipaddress.IPv4Address(packed))


def ipv6_to_bytes(address: str) -> bytes:
    return ipaddress.IPv6Address(address).packed


def bytes_to_ipv6(raw: bytes | bytearray | list[int] | tuple[int, ...]) -> str:
    return str(ipaddress.IPv6Address(bytes(raw)))


def split_dns_tokens(raw: str | list[str] | tuple[str, ...] | None) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        parts = re.split(r"[\s,;]+", raw.strip())
    else:
        parts = [str(item).strip() for item in raw]
    return [part for part in parts if part]


def validate_dns_servers(
    servers: list[str] | tuple[str, ...] | str | None,
    *,
    allow_local: bool = False,
) -> tuple[list[str], list[str]]:
    tokens = split_dns_tokens(servers)
    ipv4_servers: list[str] = []
    ipv6_servers: list[str] = []

    for token in tokens:
        try:
            parsed = ipaddress.ip_address(token)
        except ValueError as error:
            raise ValueError(f"Invalid DNS IP address: {token}") from error

        if not allow_local and (parsed.is_loopback or parsed.is_link_local):
            raise ValueError(
                f"Loopback or link-local DNS address rejected ({token}); "
                "pass allow_local to allow it"
            )

        normalized = str(parsed)
        target = ipv4_servers if parsed.version == 4 else ipv6_servers
        if normalized not in target:
            target.append(normalized)

    return ipv4_servers, ipv6_servers


def validate_dot_hostname(hostname: str | None) -> str | None:
    if hostname is None:
        return None
    cleaned = hostname.strip().rstrip(".").lower()
    if not cleaned:
        return None
    if len(cleaned) > 253 or "." not in cleaned:
        raise ValueError(f"Invalid Private DNS hostname: {hostname}")

    for label in cleaned.split("."):
        if not HOSTNAME_LABEL_PATTERN.match(label):
            raise ValueError(f"Invalid Private DNS hostname: {hostname}")

    return cleaned


def validate_search_domains(raw: str | list[str] | tuple[str, ...] | None) -> list[str]:
    domains: list[str] = []
    for token in split_dns_tokens(raw):
        cleaned = token.strip().rstrip(".").lower()
        if not cleaned:
            continue
        if len(cleaned) > 253:
            raise ValueError(f"Invalid search domain: {token}")
        for label in cleaned.split("."):
            if not HOSTNAME_LABEL_PATTERN.match(label):
                raise ValueError(f"Invalid search domain: {token}")
        if cleaned not in domains:
            domains.append(cleaned)
    return domains


def parse_dns_priority(value: int | str | None) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Invalid DNS priority: {value}") from error
    if not -2147483648 <= parsed <= 2147483647:
        raise ValueError(f"DNS priority out of int32 range: {parsed}")
    return parsed


def dot_mode_from_name(mode: int | str | None) -> int | None:
    if mode is None:
        return None
    if isinstance(mode, int):
        if mode not in DOT_MODE_LABELS:
            raise ValueError(f"Unsupported Private DNS mode: {mode}")
        return mode

    cleaned = mode.strip().lower()
    if cleaned not in DOT_MODE_NAMES:
        raise ValueError(f"Unsupported Private DNS mode: {mode}")
    return DOT_MODE_NAMES[cleaned]


def dot_mode_label(mode: int | None) -> str:
    if mode is None:
        return DOT_MODE_LABELS[DOT_MODE_DEFAULT]
    return DOT_MODE_LABELS.get(mode, DOT_MODE_LABELS[DOT_MODE_DEFAULT])


def extract_dns_entry(entry: str) -> tuple[str, str | None]:
    text = str(entry).strip()
    if text.startswith("dns+tls://"):
        text = text[len("dns+tls://") :]

    hostname = None
    if "#" in text:
        text, host_part = text.split("#", 1)
        hostname = host_part.strip() or None

    if text.startswith("[") and "]" in text:
        text = text[1 : text.index("]")]

    return text.strip(), hostname


def format_dns_uri(address: str, dot_hostname: str | None = None) -> str:
    parsed = ipaddress.ip_address(address)
    if not dot_hostname:
        return str(parsed)
    host = f"[{parsed}]" if parsed.version == 6 else str(parsed)
    return f"dns+tls://{host}#{dot_hostname}"


def find_preset_for_hostname(hostname: str | None) -> tuple[str, dict] | tuple[None, None]:
    if not hostname:
        return None, None
    cleaned = hostname.strip().rstrip(".").lower()
    for key, preset in DNS_PRESETS.items():
        if preset.get("dot_hostname") == cleaned:
            return key, preset
    return None, None


def find_preset_for_servers(
    ipv4_servers: list[str] | None,
    ipv6_servers: list[str] | None = None,
) -> str | None:
    v4_set = list(ipv4_servers or [])
    v6_set = list(ipv6_servers or [])
    for key, preset in DNS_PRESETS.items():
        if v4_set and v4_set == preset["ipv4"] and (not v6_set or v6_set == preset["ipv6"]):
            return key
    return None


def resolve_dns_target(
    values: list[str] | tuple[str, ...] | str,
    *,
    allow_local: bool = False,
) -> dict:
    tokens = split_dns_tokens(values)
    if not tokens:
        raise ValueError("Provide a DNS preset name or at least one IP address")

    if len(tokens) == 1 and tokens[0].lower() in DNS_PRESETS:
        key = tokens[0].lower()
        preset = DNS_PRESETS[key]
        return {
            "preset": key,
            "ipv4": list(preset["ipv4"]),
            "ipv6": list(preset["ipv6"]),
            "dot_hostname": preset.get("dot_hostname"),
        }

    ipv4_servers, ipv6_servers = validate_dns_servers(tokens, allow_local=allow_local)
    if not ipv4_servers and not ipv6_servers:
        raise ValueError("Provide a valid DNS preset name or IP address")

    return {
        "preset": find_preset_for_servers(ipv4_servers, ipv6_servers) or "custom",
        "ipv4": ipv4_servers,
        "ipv6": ipv6_servers,
        "dot_hostname": None,
    }
