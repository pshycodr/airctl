from dbus_next.errors import DBusError
from dbus_next.signature import Variant

from airctl.dns_options import (
    bytes_to_ipv6,
    dot_mode_from_name,
    dot_mode_label,
    extract_dns_entry,
    find_preset_for_hostname,
    find_preset_for_servers,
    format_dns_uri,
    ipv4_to_u32,
    ipv6_to_bytes,
    parse_dns_priority,
    u32_to_ipv4,
    validate_dns_servers,
    validate_dot_hostname,
    validate_search_domains,
)

from ..constants import (
    ACTIVE_CONNECTION_INTERFACE,
    CONNECTION_INTERFACE,
    DEVICE_INTERFACE,
    DNS_MANAGER_INTERFACE,
    DNS_MANAGER_PATH,
    DNS_SKIP_IPV4_METHODS,
    DNS_SKIP_IPV6_METHODS,
    DNS_URI_VERSION,
    DOT_MODE_DEFAULT,
    DOT_MODE_OPPORTUNISTIC,
    DOT_MODE_STRICT,
    NM_SERVICE,
    NM_SETTINGS_PATH,
    SETTINGS_INTERFACE,
)
from .devices import DeviceMixin
from .parsing import _error_text, _get
from .profiles import ProfileMixin

DOT_SYSTEMD_RESOLVED_ERROR = (
    "DNS-over-TLS requires NetworkManager to use the systemd-resolved DNS plugin. "
    "Set '[main]\ndns=systemd-resolved' in /etc/NetworkManager/conf.d/dns.conf, "
    "enable systemd-resolved, and restart NetworkManager."
)


def _format_dbus_error(action: str, error: Exception) -> str:
    text = _error_text(error)
    lowered = text.lower()
    if "not authorized" in lowered or "permission" in lowered or "accessdenied" in lowered:
        return (
            f"Permission denied while {action} DNS settings. "
            "NetworkManager requires org.freedesktop.NetworkManager.settings.modify.system."
        )
    return f"Failed while {action} DNS settings: {text}"


def _extract_dns_section(
    section: dict,
    *,
    is_ipv6: bool,
) -> tuple[list[str], str | None]:
    servers: list[str] = []
    dot_hostname: str | None = None

    for entry in _get(section, "dns-data") or []:
        address, hostname = extract_dns_entry(str(entry))
        if address and address not in servers:
            servers.append(address)
        if hostname and not dot_hostname:
            dot_hostname = hostname

    if servers:
        return servers, dot_hostname

    raw_dns = _get(section, "dns") or []
    for item in raw_dns:
        try:
            address = bytes_to_ipv6(item) if is_ipv6 else u32_to_ipv4(item)
        except (TypeError, ValueError):
            continue
        if address not in servers:
            servers.append(address)

    return servers, dot_hostname


def _unwrap_manager_config(raw_config) -> list[dict]:
    entries: list[dict] = []
    for item in raw_config or []:
        if not isinstance(item, dict):
            continue
        unwrapped = {}
        for key, value in item.items():
            unwrapped[key] = value.value if isinstance(value, Variant) else value
        entries.append(unwrapped)
    return entries


def _merge_wifi_secrets(settings: dict, secrets: dict | None) -> None:
    if not secrets:
        return
    security_secrets = secrets.get("802-11-wireless-security")
    if not security_secrets:
        return
    target = settings.setdefault("802-11-wireless-security", {})
    for key, value in security_secrets.items():
        if key not in target:
            target[key] = value


class DnsMixin(DeviceMixin, ProfileMixin):
    async def dns_plugin_mode(self) -> str:
        await self.start()
        try:
            mode = await self._prop(DNS_MANAGER_PATH, DNS_MANAGER_INTERFACE, "Mode")
            return str(mode or "unknown")
        except DBusError:
            return "unknown"

    async def dns_manager_info(self) -> dict:
        await self.start()
        try:
            props = await self._all(DNS_MANAGER_PATH, DNS_MANAGER_INTERFACE)
        except DBusError:
            return {
                "mode": "unknown",
                "rc_manager": "unknown",
                "configuration": [],
            }

        return {
            "mode": str(props.get("Mode") or "unknown"),
            "rc_manager": str(props.get("RcManager") or "unknown"),
            "configuration": _unwrap_manager_config(props.get("Configuration")),
        }

    async def _find_connection_by_name(self, name: str):
        settings = await self.dbus.interface(NM_SERVICE, NM_SETTINGS_PATH, SETTINGS_INTERFACE)
        for path in await settings.call_list_connections():
            connection = await self.dbus.interface(NM_SERVICE, path, CONNECTION_INTERFACE)
            try:
                data = await connection.call_get_settings()
            except DBusError:
                continue
            conn_id = _get(data.get("connection") or {}, "id")
            if conn_id == name:
                return path, data
        return None, None

    async def _find_active_for_profile(self, profile_path: str):
        nm = await self._nm()
        for active_path in await nm.get_active_connections():
            try:
                props = await self._all(active_path, ACTIVE_CONNECTION_INTERFACE)
            except DBusError:
                continue
            if props.get("Connection") == profile_path:
                return active_path, props
        return None, None

    async def _resolve_dns_target(self, connection_name: str | None = None):
        if connection_name:
            profile_path, settings = await self._find_connection_by_name(connection_name)
            if profile_path is None:
                profile_path, settings = await self._find_connection(connection_name)
            if profile_path is None:
                return None, None, None, None
            active_path, active_props = await self._find_active_for_profile(profile_path)
            device_path = next(iter((active_props or {}).get("Devices") or []), None)
            return profile_path, settings, active_path, device_path

        active = await self._find_active_wifi()
        if active is None:
            return None, None, None, None

        active_path, active_props = active
        profile_path = active_props.get("Connection")
        device_path = next(iter(active_props.get("Devices") or []), None)

        if not profile_path or profile_path == "/":
            return None, None, active_path, device_path

        connection = await self.dbus.interface(NM_SERVICE, profile_path, CONNECTION_INTERFACE)
        settings = await connection.call_get_settings()
        return profile_path, settings, active_path, device_path

    async def _device_interface_name(self, device_path: str | None) -> str | None:
        if not device_path:
            return None
        try:
            return await self._prop(device_path, DEVICE_INTERFACE, "Interface")
        except DBusError:
            return None

    async def _fetch_wifi_secrets(self, profile_path: str, settings: dict) -> dict | None:
        if "802-11-wireless-security" not in settings:
            return None
        connection = await self.dbus.interface(NM_SERVICE, profile_path, CONNECTION_INTERFACE)
        try:
            return await connection.call_get_secrets("802-11-wireless-security")
        except DBusError:
            return None

    async def _reapply_device(self, device_path: str, updated_settings: dict) -> bool:
        device = await self.dbus.interface(NM_SERVICE, device_path, DEVICE_INTERFACE)
        for attempt in range(2):
            applied, version_id = await device.call_get_applied_connection(0)
            merged = dict(applied)
            for section_name in ("connection", "ipv4", "ipv6"):
                if section_name in updated_settings:
                    merged[section_name] = updated_settings[section_name]
            try:
                await device.call_reapply(merged, version_id, 0)
                return True
            except DBusError as error:
                if attempt == 0 and "version" in _error_text(error).lower():
                    continue
                raise
        return False

    async def _update_profile(self, profile_path: str, settings: dict) -> None:
        connection = await self.dbus.interface(NM_SERVICE, profile_path, CONNECTION_INTERFACE)
        await connection.call_update(settings)

    async def _supports_dns_uri(self) -> bool:
        return await self.version() >= DNS_URI_VERSION

    async def get_dns(self, connection: str | None = None) -> dict:
        await self.start()
        manager_info = await self.dns_manager_info()
        supports_uri = await self._supports_dns_uri()

        profile_path, settings, active_path, device_path = await self._resolve_dns_target(
            connection
        )
        if profile_path is None or settings is None:
            return {
                "connection": connection,
                "is_active": False,
                "device_interface": None,
                "ipv4_method": None,
                "ipv6_method": None,
                "ipv4_dns": [],
                "ipv6_dns": [],
                "ignore_auto": False,
                "ignore_auto_ipv4": False,
                "ignore_auto_ipv6": False,
                "dns_priority": None,
                "dns_search": [],
                "dot_mode": DOT_MODE_DEFAULT,
                "dot_label": dot_mode_label(DOT_MODE_DEFAULT),
                "dot_hostname": None,
                "preset": None,
                "plugin_mode": manager_info["mode"],
                "rc_manager": manager_info["rc_manager"],
                "manager_config": manager_info["configuration"],
                "supports_dot_uri": supports_uri,
            }

        conn_section = settings.get("connection") or {}
        ipv4_section = settings.get("ipv4") or {}
        ipv6_section = settings.get("ipv6") or {}

        ipv4_dns, v4_hostname = _extract_dns_section(ipv4_section, is_ipv6=False)
        ipv6_dns, v6_hostname = _extract_dns_section(ipv6_section, is_ipv6=True)

        ignore_v4 = bool(_get(ipv4_section, "ignore-auto-dns", False))
        ignore_v6 = bool(_get(ipv6_section, "ignore-auto-dns", False))

        raw_priority = _get(ipv4_section, "dns-priority")
        if raw_priority is None:
            raw_priority = _get(ipv6_section, "dns-priority")

        search_domains = [str(item) for item in (_get(ipv4_section, "dns-search") or [])]
        if not search_domains:
            search_domains = [str(item) for item in (_get(ipv6_section, "dns-search") or [])]

        dot_mode = int(_get(conn_section, "dns-over-tls", DOT_MODE_DEFAULT))
        dot_hostname = v4_hostname or v6_hostname
        preset = find_preset_for_servers(ipv4_dns, ipv6_dns)
        if not preset and dot_hostname:
            preset, _ = find_preset_for_hostname(dot_hostname)

        return {
            "connection": str(_get(conn_section, "id") or connection or ""),
            "is_active": active_path is not None,
            "device_interface": await self._device_interface_name(device_path),
            "ipv4_method": str(_get(ipv4_section, "method") or "auto"),
            "ipv6_method": str(_get(ipv6_section, "method") or "auto"),
            "ipv4_dns": ipv4_dns,
            "ipv6_dns": ipv6_dns,
            "ignore_auto": ignore_v4 or ignore_v6,
            "ignore_auto_ipv4": ignore_v4,
            "ignore_auto_ipv6": ignore_v6,
            "dns_priority": int(raw_priority) if raw_priority is not None else None,
            "dns_search": search_domains,
            "dot_mode": dot_mode,
            "dot_label": dot_mode_label(dot_mode),
            "dot_hostname": dot_hostname,
            "preset": preset,
            "plugin_mode": manager_info["mode"],
            "rc_manager": manager_info["rc_manager"],
            "manager_config": manager_info["configuration"],
            "supports_dot_uri": supports_uri,
        }

    def _apply_family_dns(
        self,
        settings: dict,
        family: str,
        servers: list[str],
        *,
        ignore_auto: bool,
        dns_priority: int | None,
        dns_search: list[str] | None,
        dot_hostname: str | None,
        use_uri: bool,
    ) -> bool:
        section = settings.setdefault(family, {})
        method = str(_get(section, "method") or "auto")
        skip_methods = DNS_SKIP_IPV6_METHODS if family == "ipv6" else DNS_SKIP_IPV4_METHODS
        if method in skip_methods:
            return False

        if servers:
            if use_uri and dot_hostname:
                uris = [format_dns_uri(ip, dot_hostname) for ip in servers]
                section["dns-data"] = Variant("as", uris)
                section.pop("dns", None)
            elif family == "ipv6":
                section["dns"] = Variant("aay", [ipv6_to_bytes(ip) for ip in servers])
                section.pop("dns-data", None)
            else:
                section["dns"] = Variant("au", [ipv4_to_u32(ip) for ip in servers])
                section.pop("dns-data", None)

        section["ignore-auto-dns"] = Variant("b", bool(ignore_auto))

        if dns_priority is not None:
            section["dns-priority"] = Variant("i", int(dns_priority))
        elif "dns-priority" in section:
            section.pop("dns-priority", None)

        if dns_search is not None:
            if dns_search:
                section["dns-search"] = Variant("as", dns_search)
            else:
                section.pop("dns-search", None)

        return True

    async def set_dns(
        self,
        servers_v4: list[str] | None = None,
        servers_v6: list[str] | None = None,
        *,
        dot: int | str | None = None,
        dot_hostname: str | None = None,
        ignore_auto: bool = True,
        dns_priority: int | str | None = -1,
        dns_search: list[str] | str | None = None,
        connection: str | None = None,
        allow_local: bool = False,
    ) -> dict:
        valid_v4, extra_v6 = validate_dns_servers(servers_v4 or [], allow_local=allow_local)
        extra_v4, valid_v6 = validate_dns_servers(servers_v6 or [], allow_local=allow_local)
        valid_v4 = list(dict.fromkeys(valid_v4 + extra_v4))
        valid_v6 = list(dict.fromkeys(valid_v6 + extra_v6))

        dot_mode = dot_mode_from_name(dot)
        clean_hostname = validate_dot_hostname(dot_hostname)
        clean_search = validate_search_domains(dns_search) if dns_search is not None else None
        priority = parse_dns_priority(dns_priority)

        await self.start()

        plugin_mode = await self.dns_plugin_mode()
        if dot_mode in (DOT_MODE_OPPORTUNISTIC, DOT_MODE_STRICT):
            if plugin_mode != "systemd-resolved":
                raise RuntimeError(DOT_SYSTEMD_RESOLVED_ERROR)

        profile_path, settings, active_path, device_path = await self._resolve_dns_target(
            connection
        )
        if profile_path is None or settings is None:
            target = connection or "active Wi-Fi connection"
            return {"success": False, "message": f"No connection found for {target}"}

        supports_uri = await self._supports_dns_uri()
        use_uri = (
            supports_uri
            and clean_hostname is not None
            and dot_mode in (DOT_MODE_OPPORTUNISTIC, DOT_MODE_STRICT)
        )

        secrets = await self._fetch_wifi_secrets(profile_path, settings)
        _merge_wifi_secrets(settings, secrets)

        self._apply_family_dns(
            settings,
            "ipv4",
            valid_v4,
            ignore_auto=ignore_auto,
            dns_priority=priority,
            dns_search=clean_search,
            dot_hostname=clean_hostname,
            use_uri=use_uri,
        )
        self._apply_family_dns(
            settings,
            "ipv6",
            valid_v6,
            ignore_auto=ignore_auto,
            dns_priority=priority,
            dns_search=clean_search,
            dot_hostname=clean_hostname,
            use_uri=use_uri,
        )

        conn_section = settings.setdefault("connection", {})
        if dot_mode is not None:
            conn_section["dns-over-tls"] = Variant("i", dot_mode)

        try:
            await self._update_profile(profile_path, settings)
        except Exception as error:
            return {"success": False, "message": _format_dbus_error("updating", error)}

        reapplied = False
        reapply_warning = None
        if active_path and device_path:
            try:
                reapplied = await self._reapply_device(device_path, settings)
            except Exception as error:
                reapply_warning = _format_dbus_error("reapplying", error)

        conn_id = str(_get(conn_section, "id") or connection or "")
        result = {
            "success": True,
            "message": f"Updated DNS settings for {conn_id}",
            "connection": conn_id,
            "reapplied": reapplied,
            "used_dot_uri": use_uri,
            "plugin_mode": plugin_mode,
        }
        if clean_hostname and dot_mode in (DOT_MODE_OPPORTUNISTIC, DOT_MODE_STRICT) and not use_uri:
            result["note"] = (
                "NetworkManager < 1.42 does not support dns+tls:// hostname pinning; "
                "using DoT mode without URI hostname."
            )
        if reapply_warning:
            result["warning"] = reapply_warning
        return result

    async def reset_dns(self, connection: str | None = None) -> dict:
        await self.start()

        profile_path, settings, active_path, device_path = await self._resolve_dns_target(
            connection
        )
        if profile_path is None or settings is None:
            target = connection or "active Wi-Fi connection"
            return {"success": False, "message": f"No connection found for {target}"}

        secrets = await self._fetch_wifi_secrets(profile_path, settings)
        _merge_wifi_secrets(settings, secrets)

        for family, skip_methods in (
            ("ipv4", DNS_SKIP_IPV4_METHODS),
            ("ipv6", DNS_SKIP_IPV6_METHODS),
        ):
            section = settings.get(family)
            if not section:
                continue
            method = str(_get(section, "method") or "auto")
            if method in skip_methods:
                continue
            for key in ("dns", "dns-data", "dns-priority", "dns-search"):
                section.pop(key, None)
            section["ignore-auto-dns"] = Variant("b", False)

        conn_section = settings.setdefault("connection", {})
        conn_section["dns-over-tls"] = Variant("i", DOT_MODE_DEFAULT)

        try:
            await self._update_profile(profile_path, settings)
        except Exception as error:
            return {"success": False, "message": _format_dbus_error("resetting", error)}

        reapplied = False
        reapply_warning = None
        if active_path and device_path:
            try:
                reapplied = await self._reapply_device(device_path, settings)
            except Exception as error:
                reapply_warning = _format_dbus_error("reapplying", error)

        conn_id = str(_get(conn_section, "id") or connection or "")
        result = {
            "success": True,
            "message": f"Reset DNS settings to automatic for {conn_id}",
            "connection": conn_id,
            "reapplied": reapplied,
        }
        if reapply_warning:
            result["warning"] = reapply_warning
        return result
