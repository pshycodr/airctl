import threading
import time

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
from airctl.ui.dialog_box import DialogBox
from airctl.utils.resolved_setup import enable_systemd_resolved

PROVIDER_ITEMS = [
    ("auto", "Automatic", "Use router DHCP DNS"),
    ("adguard", "AdGuard DNS", "Blocks ads and trackers"),
    ("adguard-family", "AdGuard Family", "Blocks ads, trackers and adult sites"),
    ("adguard-unfiltered", "AdGuard Unfiltered", "No filtering"),
    ("cloudflare", "Cloudflare", "Fast and privacy-focused"),
    ("quad9", "Quad9", "Blocks malware and phishing"),
    ("google", "Google DNS", "Public DNS"),
    ("custom", "Custom", "Enter your own server or hostname"),
]


class DnsPage(Gtk.Box):
    def __init__(self, parent=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.parent = parent
        self._current_info: dict = {}
        self._selected_provider = "auto"
        self._dot_mode = DOT_MODE_OFF
        self._is_loading = False
        self._provider_checks: dict[str, Gtk.Image] = {}
        self._provider_rows: dict[str, Gtk.Box] = {}
        self._dot_buttons: dict[int, Gtk.Button] = {}

        self.append(self._build_top_bar())

        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        separator.set_margin_start(16)
        separator.set_margin_end(16)
        self.append(separator)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        body.set_margin_top(16)
        body.set_margin_start(16)
        body.set_margin_end(16)
        body.set_margin_bottom(88)

        body.append(self._build_hero_card())
        body.append(self._build_encryption_row())
        body.append(self._build_providers_section())
        body.append(self._build_advanced_expander())

        self._feedback_label = Gtk.Label(label="")
        self._feedback_label.set_wrap(True)
        self._feedback_label.set_xalign(0)
        self._feedback_label.set_visible(False)
        body.append(self._feedback_label)

        body.append(self._build_footer_actions())

        scrolled.set_child(body)
        self.append(scrolled)
        self._sync_dot_ui()

    def _build_top_bar(self) -> Gtk.Box:
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        bar.set_margin_top(16)
        bar.set_margin_bottom(16)
        bar.set_margin_start(16)
        bar.set_margin_end(16)

        title = Gtk.Label(label="Private DNS")
        title.set_halign(Gtk.Align.START)
        title.set_hexpand(True)
        title.add_css_class("wifi-toggle-label")

        self._spinner = Gtk.Spinner()
        self._spinner.set_visible(False)

        self._refresh_btn = Gtk.Button()
        self._refresh_btn.set_icon_name("view-refresh-symbolic")
        self._refresh_btn.add_css_class("flat")
        self._refresh_btn.add_css_class("circular")
        self._refresh_btn.set_tooltip_text("Refresh DNS settings")
        self._refresh_btn.connect("clicked", lambda _btn: self.refresh())

        bar.append(title)
        bar.append(self._spinner)
        bar.append(self._refresh_btn)
        return bar

    def _build_hero_card(self) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        card.add_css_class("connected-card")

        self._hero_icon = Gtk.Image.new_from_icon_name("network-server-symbolic")
        self._hero_icon.set_pixel_size(28)
        self._hero_icon.add_css_class("signal-excellent")

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        text_box.set_hexpand(True)

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._conn_label = Gtk.Label(label="Checking connection...")
        self._conn_label.set_halign(Gtk.Align.START)
        self._conn_label.add_css_class("connected-ssid")

        self._badge_label = Gtk.Label(label="")
        self._badge_label.set_halign(Gtk.Align.START)
        self._badge_label.add_css_class("connected-ssid-freq")

        title_row.append(self._conn_label)
        title_row.append(self._badge_label)

        self._status_sub = Gtk.Label(label="Automatic (DHCP)")
        self._status_sub.set_halign(Gtk.Align.START)
        self._status_sub.set_ellipsize(3)
        self._status_sub.add_css_class("dns-muted")

        text_box.append(title_row)
        text_box.append(self._status_sub)

        self._lock_icon = Gtk.Image.new_from_icon_name("channel-secure-symbolic")
        self._lock_icon.set_pixel_size(18)
        self._lock_icon.set_opacity(0.85)
        self._lock_icon.set_visible(False)

        card.append(self._hero_icon)
        card.append(text_box)
        card.append(self._lock_icon)
        return card

    def _build_encryption_row(self) -> Gtk.Box:
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        label = Gtk.Label(label="Mode")
        label.set_halign(Gtk.Align.START)
        label.set_hexpand(True)
        label.add_css_class("dns-section-label")

        segmented = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        segmented.add_css_class("dns-segmented")
        for mode, text in (
            (DOT_MODE_OFF, "Off"),
            (DOT_MODE_OPPORTUNISTIC, "Auto"),
            (DOT_MODE_STRICT, "Hostname"),
        ):
            btn = Gtk.Button(label=text)
            btn.add_css_class("dns-segment-btn")
            btn.connect("clicked", lambda _b, m=mode: self._set_dot_mode(m))
            self._dot_buttons[mode] = btn
            segmented.append(btn)

        header.append(label)
        header.append(segmented)
        wrapper.append(header)

        self._hostname_entry = Gtk.Entry()
        self._hostname_entry.set_placeholder_text("family.adguard-dns.com")
        self._hostname_entry.add_css_class("password-entry")
        self._hostname_entry.set_visible(False)
        wrapper.append(self._hostname_entry)

        return wrapper

    def _build_providers_section(self) -> Gtk.Box:
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        heading = Gtk.Label(label="Providers")
        heading.set_halign(Gtk.Align.START)
        heading.add_css_class("networks-title")
        section.append(heading)

        list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for key, title, subtitle in PROVIDER_ITEMS:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.add_css_class("network-item")

            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            text_box.set_hexpand(True)

            name_label = Gtk.Label(label=title)
            name_label.set_halign(Gtk.Align.START)
            name_label.add_css_class("connected-ssid")

            desc_label = Gtk.Label(label=subtitle)
            desc_label.set_halign(Gtk.Align.START)
            desc_label.add_css_class("dns-muted")

            text_box.append(name_label)
            text_box.append(desc_label)

            check = Gtk.Image.new_from_icon_name("object-select-symbolic")
            check.set_pixel_size(16)
            check.set_visible(False)

            row.append(text_box)
            row.append(check)

            click = Gtk.GestureClick()
            click.connect("released", lambda *_, k=key: self._select_provider(k))
            row.add_controller(click)

            self._provider_rows[key] = row
            self._provider_checks[key] = check
            list_box.append(row)

        section.append(list_box)
        return section

    def _build_advanced_expander(self) -> Gtk.Expander:
        self._advanced_expander = Gtk.Expander(label="Advanced")
        self._advanced_expander.add_css_class("dns-expander")

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_margin_top(10)

        v4_label = Gtk.Label(label="IPv4 DNS servers")
        v4_label.set_xalign(0)
        v4_label.add_css_class("dns-muted")
        self._ipv4_entry = Gtk.Entry()
        self._ipv4_entry.set_placeholder_text("94.140.14.15, 94.140.15.16")
        self._ipv4_entry.add_css_class("dns-entry")

        v6_label = Gtk.Label(label="IPv6 DNS servers")
        v6_label.set_xalign(0)
        v6_label.add_css_class("dns-muted")
        self._ipv6_entry = Gtk.Entry()
        self._ipv6_entry.set_placeholder_text("2a10:50c0::bad1:ff, 2a10:50c0::bad2:ff")
        self._ipv6_entry.add_css_class("dns-entry")

        ignore_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ignore_label = Gtk.Label(label="Ignore automatic (DHCP) DNS")
        ignore_label.set_xalign(0)
        ignore_label.set_hexpand(True)
        ignore_label.add_css_class("dns-muted")
        self._ignore_auto_switch = Gtk.Switch()
        self._ignore_auto_switch.set_active(True)
        ignore_row.append(ignore_label)
        ignore_row.append(self._ignore_auto_switch)

        priority_label = Gtk.Label(label="Priority (negative = exclusive)")
        priority_label.set_xalign(0)
        priority_label.add_css_class("dns-muted")
        self._priority_entry = Gtk.Entry()
        self._priority_entry.set_text("-1")
        self._priority_entry.add_css_class("dns-entry")

        search_label = Gtk.Label(label="Search domains")
        search_label.set_xalign(0)
        search_label.add_css_class("dns-muted")
        self._search_entry = Gtk.Entry()
        self._search_entry.set_placeholder_text("home.arpa")
        self._search_entry.add_css_class("dns-entry")

        for widget in (
            v4_label,
            self._ipv4_entry,
            v6_label,
            self._ipv6_entry,
            ignore_row,
            priority_label,
            self._priority_entry,
            search_label,
            self._search_entry,
        ):
            body.append(widget)

        self._advanced_expander.set_child(body)
        return self._advanced_expander

    def _build_footer_actions(self) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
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

    def _set_dot_mode(self, mode: int):
        self._dot_mode = mode
        if mode in (DOT_MODE_OPPORTUNISTIC, DOT_MODE_STRICT):
            self._ignore_auto_switch.set_active(True)
        self._sync_dot_ui()

    def _sync_dot_ui(self):
        for mode, btn in self._dot_buttons.items():
            if mode == self._dot_mode:
                btn.add_css_class("dns-segment-btn-active")
            else:
                btn.remove_css_class("dns-segment-btn-active")
        self._hostname_entry.set_visible(self._dot_mode == DOT_MODE_STRICT)

    def _select_provider(self, key: str):
        self._selected_provider = key
        for item_key, check in self._provider_checks.items():
            row = self._provider_rows[item_key]
            is_selected = item_key == key
            check.set_visible(is_selected)
            if is_selected:
                row.add_css_class("dns-row-selected")
            else:
                row.remove_css_class("dns-row-selected")

        if key == "auto":
            self._ipv4_entry.set_text("")
            self._ipv6_entry.set_text("")
            self._hostname_entry.set_text("")
            self._ignore_auto_switch.set_active(False)
            self._set_dot_mode(DOT_MODE_OFF)
        elif key == "custom":
            self._ignore_auto_switch.set_active(True)
            self._advanced_expander.set_expanded(True)
        elif key in DNS_PRESETS:
            preset = DNS_PRESETS[key]
            self._ipv4_entry.set_text(", ".join(preset["ipv4"]))
            self._ipv6_entry.set_text(", ".join(preset["ipv6"]))
            self._hostname_entry.set_text(preset.get("dot_hostname") or "")
            self._ignore_auto_switch.set_active(True)

    def _set_feedback(self, message: str, *, is_error: bool = False):
        if not message:
            self._feedback_label.set_visible(False)
            return
        self._feedback_label.set_text(message)
        self._feedback_label.remove_css_class("inline-error")
        self._feedback_label.remove_css_class("dns-success")
        self._feedback_label.add_css_class("inline-error" if is_error else "dns-success")
        self._feedback_label.set_visible(True)

    def _set_busy(self, is_busy: bool):
        self._save_btn.set_sensitive(not is_busy)
        self._reset_btn.set_sensitive(not is_busy)
        self._refresh_btn.set_sensitive(not is_busy)
        self._spinner.set_visible(is_busy)
        if is_busy:
            self._spinner.start()
        else:
            self._spinner.stop()

    def refresh(self):
        if self._is_loading:
            return
        self._is_loading = True
        self._set_busy(True)

        def worker():
            info = NetworkManager.get_dns()
            GLib.idle_add(self._apply_loaded_info, info)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_loaded_info(self, info: dict) -> bool:
        self._is_loading = False
        self._set_busy(False)
        self._current_info = info or {}

        conn = info.get("connection") or "Not connected"
        iface = info.get("device_interface")
        plugin = info.get("plugin_mode") or "default"
        dot_mode = info.get("dot_mode", DOT_MODE_DEFAULT)

        self._conn_label.set_text(conn)
        self._badge_label.set_text(iface or "")

        active_servers = self._extract_active_servers(info)
        if active_servers:
            sub_text = ", ".join(active_servers)
        else:
            sub_text = "Automatic (DHCP)"

        if dot_mode == DOT_MODE_STRICT:
            sub_text = f"{sub_text} · Private DNS"
        elif dot_mode == DOT_MODE_OPPORTUNISTIC:
            sub_text = f"{sub_text} · Auto DoT"
        self._status_sub.set_text(f"{sub_text} · {plugin}")
        self._lock_icon.set_visible(dot_mode in (DOT_MODE_OPPORTUNISTIC, DOT_MODE_STRICT))

        self._ipv4_entry.set_text(", ".join(info.get("ipv4_dns") or []))
        self._ipv6_entry.set_text(", ".join(info.get("ipv6_dns") or []))
        self._hostname_entry.set_text(info.get("dot_hostname") or "")
        self._ignore_auto_switch.set_active(bool(info.get("ignore_auto", False)))
        priority = info.get("dns_priority")
        self._priority_entry.set_text(str(priority) if priority is not None else "-1")
        self._search_entry.set_text(", ".join(info.get("dns_search") or []))

        if dot_mode == DOT_MODE_STRICT:
            self._dot_mode = DOT_MODE_STRICT
        elif dot_mode == DOT_MODE_OPPORTUNISTIC:
            self._dot_mode = DOT_MODE_OPPORTUNISTIC
        else:
            self._dot_mode = DOT_MODE_OFF
        self._sync_dot_ui()

        preset = info.get("preset")
        if preset in self._provider_rows:
            self._selected_provider = preset
        elif info.get("ipv4_dns") or info.get("ipv6_dns"):
            self._selected_provider = "custom"
        else:
            self._selected_provider = "auto"

        for item_key, check in self._provider_checks.items():
            row = self._provider_rows[item_key]
            is_selected = item_key == self._selected_provider
            check.set_visible(is_selected)
            if is_selected:
                row.add_css_class("dns-row-selected")
            else:
                row.remove_css_class("dns-row-selected")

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
        if self._selected_provider == "auto" and self._dot_mode == DOT_MODE_OFF:
            self._on_reset_clicked()
            return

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
            hostname = (
                validate_dot_hostname(raw_host) if self._dot_mode == DOT_MODE_STRICT else None
            )
        except ValueError as error:
            self._set_feedback(str(error), is_error=True)
            return

        if self._dot_mode == DOT_MODE_STRICT and not hostname:
            self._set_feedback("Enter a Private DNS provider hostname.", is_error=True)
            return

        if self._dot_mode == DOT_MODE_STRICT and hostname and not v4_servers and not v6_servers:
            _, preset = find_preset_for_hostname(hostname)
            if preset:
                v4_servers = list(preset["ipv4"])
                v6_servers = list(preset["ipv6"])

        payload = {
            "connection": self._current_info.get("connection") or None,
            "v4": v4_servers,
            "v6": v6_servers,
            "dot": self._dot_mode,
            "dot_hostname": hostname,
            "ignore_auto": ignore_auto,
            "dns_priority": raw_priority,
            "dns_search": raw_search if raw_search else [],
        }

        needs_resolved = self._dot_mode in (DOT_MODE_OPPORTUNISTIC, DOT_MODE_STRICT)
        plugin_mode = self._current_info.get("plugin_mode") or "default"
        if needs_resolved and plugin_mode != "systemd-resolved":
            self._prompt_enable_resolved(plugin_mode, payload)
            return

        self._apply_dns_payload(payload)

    def _prompt_enable_resolved(self, current_mode: str, payload: dict):
        def on_decision(password: str | None):
            if not password:
                self._set_feedback(
                    "Encrypted Private DNS needs systemd-resolved. "
                    "Switch Mode to Off for plain DNS.",
                    is_error=True,
                )
                return
            self._enable_resolved_then_save(payload, password)

        DialogBox(self.parent, "", on_decision).private_dns_setup(current_mode)

    def _enable_resolved_then_save(self, payload: dict, password: str):
        self._set_busy(True)
        self._set_feedback("Enabling systemd-resolved...")

        def worker():
            setup_result = enable_systemd_resolved(password)
            if not setup_result.get("success"):
                GLib.idle_add(self._on_action_complete, setup_result)
                return

            GLib.idle_add(self._set_feedback, "Restarting NetworkManager and applying DNS...")

            for _ in range(30):
                plugin_ready = NetworkManager.dns_plugin_mode() == "systemd-resolved"
                active = NetworkManager.get_active_network_info()
                if plugin_ready and active.connection:
                    break
                time.sleep(0.5)

            result = NetworkManager.set_dns(
                payload["v4"],
                payload["v6"],
                dot=payload["dot"],
                dot_hostname=payload["dot_hostname"],
                ignore_auto=payload["ignore_auto"],
                dns_priority=payload["dns_priority"],
                dns_search=payload["dns_search"],
                connection=payload.get("connection"),
            )
            GLib.idle_add(self._on_action_complete, result)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_dns_payload(self, payload: dict):
        self._set_busy(True)
        self._set_feedback("Applying DNS settings...")

        def worker():
            result = NetworkManager.set_dns(
                payload["v4"],
                payload["v6"],
                dot=payload["dot"],
                dot_hostname=payload["dot_hostname"],
                ignore_auto=payload["ignore_auto"],
                dns_priority=payload["dns_priority"],
                dns_search=payload["dns_search"],
            )
            GLib.idle_add(self._on_action_complete, result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_reset_clicked(self):
        self._set_busy(True)
        self._set_feedback("Resetting DNS to automatic...")

        def worker():
            result = NetworkManager.reset_dns()
            GLib.idle_add(self._on_action_complete, result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_action_complete(self, result: dict) -> bool:
        self._set_busy(False)
        if result.get("success"):
            message = result.get("message") or "DNS settings updated"
            if result.get("warning"):
                message = f"{message}\n{result['warning']}"
            self._set_feedback(message, is_error=False)
            self.refresh()
        else:
            self._set_feedback(result.get("message") or "DNS update failed", is_error=True)
        return False
