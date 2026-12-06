import threading

from gi.repository import GLib, Gtk

from airctl.dbus.constants import (
    DNS_PRESETS,
    DOT_MODE_DEFAULT,
    DOT_MODE_OFF,
    DOT_MODE_OPPORTUNISTIC,
    DOT_MODE_STRICT,
)
from airctl.dns_options import (
    find_preset_for_hostname,
    split_dns_tokens,
    validate_dns_servers,
    validate_dot_hostname,
)
from airctl.network_manager import NetworkManager


class DnsPage(Gtk.ScrolledWindow):
    def __init__(self):
        super().__init__()
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_vexpand(True)
        self.set_hexpand(True)

        self._current_info: dict = {}
        self._is_loading = False
        self._is_updating_controls = False

        container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        container.set_margin_top(14)
        container.set_margin_start(16)
        container.set_margin_end(16)
        container.set_margin_bottom(84)
        self.set_child(container)

        container.append(self._build_header_row())
        container.append(self._build_status_card())
        container.append(self._build_private_dns_card())
        container.append(self._build_servers_card())
        container.append(self._build_advanced_expander())

        self._feedback_label = Gtk.Label(label="")
        self._feedback_label.set_wrap(True)
        self._feedback_label.set_xalign(0)
        self._feedback_label.set_visible(False)
        self._feedback_label.add_css_class("dns-feedback")
        container.append(self._feedback_label)

        container.append(self._build_action_row())
        self._sync_dot_controls()

    def _build_header_row(self) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label="DNS Settings")
        title.set_halign(Gtk.Align.START)
        title.set_hexpand(True)
        title.add_css_class("networks-title")

        refresh_btn = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        refresh_btn.set_tooltip_text("Refresh DNS settings")
        refresh_btn.add_css_class("flat")
        refresh_btn.add_css_class("network-info-button")
        refresh_btn.connect("clicked", lambda _btn: self.refresh())

        row.append(title)
        row.append(refresh_btn)
        return row

    def _build_status_card(self) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        card.add_css_class("dns-card")

        self._conn_label = Gtk.Label(label="Loading active connection...")
        self._conn_label.set_xalign(0)
        self._conn_label.add_css_class("dns-card-title")

        self._backend_label = Gtk.Label(label="DNS backend: checking...")
        self._backend_label.set_xalign(0)
        self._backend_label.set_wrap(True)
        self._backend_label.add_css_class("dns-muted")

        self._active_ns_label = Gtk.Label(label="Active servers: -")
        self._active_ns_label.set_xalign(0)
        self._active_ns_label.set_wrap(True)
        self._active_ns_label.add_css_class("dns-muted")

        card.append(self._conn_label)
        card.append(self._backend_label)
        card.append(self._active_ns_label)
        return card

    def _build_private_dns_card(self) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("dns-card")

        heading = Gtk.Label(label="Private DNS Mode")
        heading.set_xalign(0)
        heading.add_css_class("dns-card-title")
        card.append(heading)

        self._dot_off_radio = Gtk.CheckButton(label="Off")
        self._dot_auto_radio = Gtk.CheckButton(label="Automatic (opportunistic DoT)")
        self._dot_strict_radio = Gtk.CheckButton(label="Private DNS provider hostname")

        self._dot_auto_radio.set_group(self._dot_off_radio)
        self._dot_strict_radio.set_group(self._dot_off_radio)
        self._dot_off_radio.set_active(True)

        for radio in (self._dot_off_radio, self._dot_auto_radio, self._dot_strict_radio):
            radio.add_css_class("dns-radio")
            radio.connect("toggled", lambda _btn: self._sync_dot_controls())
            card.append(radio)

        self._hostname_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._hostname_box.set_margin_top(2)

        host_caption = Gtk.Label(label="Hostname")
        host_caption.set_xalign(0)
        host_caption.add_css_class("dns-field-label")

        self._hostname_entry = Gtk.Entry()
        self._hostname_entry.set_placeholder_text("family.adguard-dns.com")
        self._hostname_entry.add_css_class("dns-entry")

        chips = Gtk.FlowBox()
        chips.set_selection_mode(Gtk.SelectionMode.NONE)
        chips.set_row_spacing(4)
        chips.set_column_spacing(4)
        chips.set_max_children_per_line(3)

        quick_hosts = (
            ("AdGuard", "dns.adguard-dns.com"),
            ("Family", "family.adguard-dns.com"),
            ("Unfiltered", "unfiltered.adguard-dns.com"),
            ("Cloudflare", "one.one.one.one"),
            ("Quad9", "dns.quad9.net"),
        )
        for label, host in quick_hosts:
            chip = Gtk.Button(label=label)
            chip.add_css_class("dns-chip")
            chip.connect("clicked", lambda _btn, h=host: self._apply_quick_hostname(h))
            chips.append(chip)

        self._hostname_box.append(host_caption)
        self._hostname_box.append(self._hostname_entry)
        self._hostname_box.append(chips)
        card.append(self._hostname_box)

        self._dot_warning_label = Gtk.Label(
            label=(
                "Encrypted Private DNS requires NetworkManager to use the "
                "systemd-resolved plugin. Configure dns=systemd-resolved in "
                "/etc/NetworkManager/conf.d/dns.conf to enable DoT."
            )
        )
        self._dot_warning_label.set_xalign(0)
        self._dot_warning_label.set_wrap(True)
        self._dot_warning_label.add_css_class("dns-warning")
        self._dot_warning_label.set_visible(False)
        card.append(self._dot_warning_label)

        note = Gtk.Label(
            label="Plain DNS uses IPv4/IPv6 servers directly. DoT encrypts queries via TLS."
        )
        note.set_xalign(0)
        note.set_wrap(True)
        note.add_css_class("dns-muted")
        card.append(note)
        return card

    def _build_servers_card(self) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("dns-card")

        heading = Gtk.Label(label="DNS Provider & Servers")
        heading.set_xalign(0)
        heading.add_css_class("dns-card-title")
        card.append(heading)

        self._preset_keys = ["custom", *DNS_PRESETS.keys()]
        preset_labels = ["Custom / Manual"] + [DNS_PRESETS[k]["label"] for k in DNS_PRESETS]
        self._preset_dropdown = Gtk.DropDown.new_from_strings(preset_labels)
        self._preset_dropdown.add_css_class("dns-dropdown")
        self._preset_dropdown.connect("notify::selected", self._on_preset_selected)
        card.append(self._preset_dropdown)

        v4_label = Gtk.Label(label="IPv4 DNS Servers")
        v4_label.set_xalign(0)
        v4_label.add_css_class("dns-field-label")
        self._ipv4_entry = Gtk.Entry()
        self._ipv4_entry.set_placeholder_text("94.140.14.14, 94.140.15.15")
        self._ipv4_entry.add_css_class("dns-entry")

        v6_label = Gtk.Label(label="IPv6 DNS Servers")
        v6_label.set_xalign(0)
        v6_label.add_css_class("dns-field-label")
        self._ipv6_entry = Gtk.Entry()
        self._ipv6_entry.set_placeholder_text("2a10:50c0::ad1:ff, 2a10:50c0::ad2:ff")
        self._ipv6_entry.add_css_class("dns-entry")

        card.append(v4_label)
        card.append(self._ipv4_entry)
        card.append(v6_label)
        card.append(self._ipv6_entry)
        return card

    def _build_advanced_expander(self) -> Gtk.Expander:
        expander = Gtk.Expander(label="Advanced DNS Options")
        expander.add_css_class("dns-card")

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        body.set_margin_top(8)

        ignore_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ignore_label = Gtk.Label(label="Ignore automatic (DHCP) DNS")
        ignore_label.set_xalign(0)
        ignore_label.set_hexpand(True)
        self._ignore_auto_switch = Gtk.Switch()
        self._ignore_auto_switch.set_active(True)
        ignore_row.append(ignore_label)
        ignore_row.append(self._ignore_auto_switch)

        priority_label = Gtk.Label(label="DNS priority (negative = exclusive)")
        priority_label.set_xalign(0)
        priority_label.add_css_class("dns-field-label")
        self._priority_entry = Gtk.Entry()
        self._priority_entry.set_text("-1")
        self._priority_entry.set_placeholder_text("-1")
        self._priority_entry.add_css_class("dns-entry")

        search_label = Gtk.Label(label="Search domains")
        search_label.set_xalign(0)
        search_label.add_css_class("dns-field-label")
        self._search_entry = Gtk.Entry()
        self._search_entry.set_placeholder_text("home.arpa, local.lan")
        self._search_entry.add_css_class("dns-entry")

        body.append(ignore_row)
        body.append(priority_label)
        body.append(self._priority_entry)
        body.append(search_label)
        body.append(self._search_entry)
        expander.set_child(body)
        return expander

    def _build_action_row(self) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_halign(Gtk.Align.END)

        self._reset_btn = Gtk.Button(label="Reset")
        self._reset_btn.add_css_class("dns-secondary-btn")
        self._reset_btn.connect("clicked", lambda _btn: self._on_reset_clicked())

        self._save_btn = Gtk.Button(label="Save")
        self._save_btn.add_css_class("dns-primary-btn")
        self._save_btn.connect("clicked", lambda _btn: self._on_save_clicked())

        row.append(self._reset_btn)
        row.append(self._save_btn)
        return row

    def _apply_quick_hostname(self, hostname: str):
        self._hostname_entry.set_text(hostname)
        preset_key, preset = find_preset_for_hostname(hostname)
        if preset_key and preset:
            self._is_updating_controls = True
            self._preset_dropdown.set_selected(self._preset_keys.index(preset_key))
            self._ipv4_entry.set_text(", ".join(preset["ipv4"]))
            self._ipv6_entry.set_text(", ".join(preset["ipv6"]))
            self._ignore_auto_switch.set_active(True)
            self._is_updating_controls = False

    def _on_preset_selected(self, dropdown, _param):
        if self._is_updating_controls:
            return
        index = dropdown.get_selected()
        if index <= 0 or index >= len(self._preset_keys):
            return
        key = self._preset_keys[index]
        preset = DNS_PRESETS[key]
        self._ipv4_entry.set_text(", ".join(preset["ipv4"]))
        self._ipv6_entry.set_text(", ".join(preset["ipv6"]))
        self._ignore_auto_switch.set_active(True)
        if preset.get("dot_hostname"):
            self._hostname_entry.set_text(preset["dot_hostname"])

    def _selected_dot_mode(self) -> int:
        if self._dot_strict_radio.get_active():
            return DOT_MODE_STRICT
        if self._dot_auto_radio.get_active():
            return DOT_MODE_OPPORTUNISTIC
        return DOT_MODE_OFF

    def _sync_dot_controls(self):
        is_strict = self._dot_strict_radio.get_active()
        self._hostname_box.set_visible(is_strict)
        plugin_mode = self._current_info.get("plugin_mode") or "unknown"
        needs_resolved = self._selected_dot_mode() in (DOT_MODE_OPPORTUNISTIC, DOT_MODE_STRICT)
        self._dot_warning_label.set_visible(
            needs_resolved and plugin_mode not in ("systemd-resolved", "unknown")
        )

    def _set_feedback(self, message: str, *, is_error: bool = False):
        if not message:
            self._feedback_label.set_visible(False)
            return
        self._feedback_label.set_text(message)
        if is_error:
            self._feedback_label.add_css_class("inline-error")
            self._feedback_label.remove_css_class("dns-success")
        else:
            self._feedback_label.add_css_class("dns-success")
            self._feedback_label.remove_css_class("inline-error")
        self._feedback_label.set_visible(True)

    def _set_busy(self, is_busy: bool):
        self._save_btn.set_sensitive(not is_busy)
        self._reset_btn.set_sensitive(not is_busy)

    def refresh(self):
        if self._is_loading:
            return
        self._is_loading = True
        self._conn_label.set_text("Loading active connection...")

        def worker():
            info = NetworkManager.get_dns()
            GLib.idle_add(self._apply_loaded_info, info)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_loaded_info(self, info: dict) -> bool:
        self._is_loading = False
        self._current_info = info or {}
        self._is_updating_controls = True

        conn = info.get("connection") or "No active Wi-Fi connection"
        iface = info.get("device_interface")
        state = "Active" if info.get("is_active") else "Inactive"
        self._conn_label.set_text(f"{conn} ({iface})" if iface else conn)

        plugin = info.get("plugin_mode") or "unknown"
        rc_manager = info.get("rc_manager") or "unknown"
        self._backend_label.set_text(f"State: {state}  |  Plugin: {plugin}  |  RC: {rc_manager}")

        active_servers = self._extract_active_servers(info)
        self._active_ns_label.set_text(
            f"Active servers: {', '.join(active_servers)}"
            if active_servers
            else "Active servers: Automatic (DHCP)"
        )

        self._ipv4_entry.set_text(", ".join(info.get("ipv4_dns") or []))
        self._ipv6_entry.set_text(", ".join(info.get("ipv6_dns") or []))
        self._hostname_entry.set_text(info.get("dot_hostname") or "")
        self._ignore_auto_switch.set_active(bool(info.get("ignore_auto", False)))
        priority = info.get("dns_priority")
        self._priority_entry.set_text(str(priority) if priority is not None else "-1")
        self._search_entry.set_text(", ".join(info.get("dns_search") or []))

        dot_mode = info.get("dot_mode", DOT_MODE_DEFAULT)
        if dot_mode == DOT_MODE_STRICT:
            self._dot_strict_radio.set_active(True)
        elif dot_mode == DOT_MODE_OPPORTUNISTIC:
            self._dot_auto_radio.set_active(True)
        else:
            self._dot_off_radio.set_active(True)

        preset = info.get("preset")
        selected = self._preset_keys.index(preset) if preset in self._preset_keys else 0
        self._preset_dropdown.set_selected(selected)

        self._is_updating_controls = False
        self._sync_dot_controls()
        return False

    @staticmethod
    def _extract_active_servers(info: dict) -> list[str]:
        servers: list[str] = []
        iface = info.get("device_interface")
        for entry in info.get("manager_config") or []:
            if iface and entry.get("interface") and entry.get("interface") != iface:
                continue
            for server in entry.get("nameservers") or []:
                text = str(server)
                if text not in servers:
                    servers.append(text)
        if servers:
            return servers
        return list(info.get("ipv4_dns") or []) + list(info.get("ipv6_dns") or [])

    def _on_save_clicked(self):
        dot_mode = self._selected_dot_mode()
        raw_v4 = self._ipv4_entry.get_text().strip()
        raw_v6 = self._ipv6_entry.get_text().strip()
        raw_host = self._hostname_entry.get_text().strip()
        raw_priority = self._priority_entry.get_text().strip() or None
        raw_search = self._search_entry.get_text().strip()
        ignore_auto = self._ignore_auto_switch.get_active()

        try:
            v4_servers, extra_v6 = validate_dns_servers(split_dns_tokens(raw_v4))
            extra_v4, v6_servers = validate_dns_servers(split_dns_tokens(raw_v6))
            v4_servers = list(dict.fromkeys(v4_servers + extra_v4))
            v6_servers = list(dict.fromkeys(v6_servers + extra_v6))
            hostname = validate_dot_hostname(raw_host) if dot_mode == DOT_MODE_STRICT else None
        except ValueError as error:
            self._set_feedback(str(error), is_error=True)
            return

        if dot_mode == DOT_MODE_STRICT and not hostname:
            self._set_feedback("Enter a Private DNS provider hostname.", is_error=True)
            return

        if dot_mode == DOT_MODE_STRICT and hostname and not v4_servers and not v6_servers:
            _, preset = find_preset_for_hostname(hostname)
            if preset:
                v4_servers = list(preset["ipv4"])
                v6_servers = list(preset["ipv6"])

        self._set_busy(True)
        self._set_feedback("Applying DNS settings...")

        def worker():
            result = NetworkManager.set_dns(
                v4_servers,
                v6_servers,
                dot=dot_mode,
                dot_hostname=hostname,
                ignore_auto=ignore_auto,
                dns_priority=raw_priority,
                dns_search=raw_search if raw_search else [],
            )
            GLib.idle_add(self._on_action_complete, result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_reset_clicked(self):
        self._set_busy(True)
        self._set_feedback("Resetting DNS settings...")

        def worker():
            result = NetworkManager.reset_dns()
            GLib.idle_add(self._on_action_complete, result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_action_complete(self, result: dict) -> bool:
        self._set_busy(False)
        if result.get("success"):
            message = result.get("message") or "DNS settings updated"
            if result.get("note"):
                message = f"{message}\n{result['note']}"
            if result.get("warning"):
                message = f"{message}\n{result['warning']}"
            self._set_feedback(message, is_error=False)
            self.refresh()
        else:
            self._set_feedback(result.get("message") or "DNS update failed", is_error=True)
        return False
