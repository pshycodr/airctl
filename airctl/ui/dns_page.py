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
    extract_dns_entry,
    find_preset_for_hostname,
    split_dns_tokens,
    validate_dns_servers,
    validate_dot_hostname,
)
from airctl.network_manager import NetworkManager
from airctl.ui.dialog_box import DialogBox
from airctl.utils.resolved_setup import enable_systemd_resolved


class DnsPage(Gtk.Box):
    def __init__(self, parent=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.parent = parent
        self._current_info: dict = {}
        self._dot_mode = DOT_MODE_OFF
        self._is_loading = False
        self._is_updating_controls = False
        self._provider_rows: dict[str, Gtk.Box] = {}
        self._provider_checks: dict[str, Gtk.Image] = {}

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
        body.append(self._build_mode_section())
        body.append(self._build_advanced_expander())
        body.append(self._build_footer_actions())

        scrolled.set_child(body)
        self.append(scrolled)
        self._sync_mode_ui()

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

        hero_icon = Gtk.Image.new_from_icon_name("network-server-symbolic")
        hero_icon.set_pixel_size(28)
        hero_icon.add_css_class("signal-excellent")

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

        card.append(hero_icon)
        card.append(text_box)
        card.append(self._lock_icon)
        return card

    def _build_mode_section(self) -> Gtk.Box:
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        heading = Gtk.Label(label="DNS Mode")
        heading.set_halign(Gtk.Align.START)
        heading.add_css_class("networks-title")
        section.append(heading)

        radio_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        radio_row.set_hexpand(True)

        self._radio_off = Gtk.CheckButton(label="Off")
        self._radio_auto = Gtk.CheckButton(label="Automatic")
        self._radio_hostname = Gtk.CheckButton(label="Private DNS")

        self._radio_auto.set_group(self._radio_off)
        self._radio_hostname.set_group(self._radio_off)
        self._radio_off.set_active(True)

        self._mode_radios = {
            DOT_MODE_OFF: self._radio_off,
            DOT_MODE_OPPORTUNISTIC: self._radio_auto,
            DOT_MODE_STRICT: self._radio_hostname,
        }

        for mode, radio in self._mode_radios.items():
            radio.add_css_class("dns-radio-row")
            radio.connect("toggled", lambda btn, m=mode: self._on_mode_toggled(btn, m))
            radio_row.append(radio)

        section.append(radio_row)

        self._hostname_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._hostname_box.set_margin_top(2)

        host_label = Gtk.Label(label="Hostname")
        host_label.set_xalign(0)
        host_label.add_css_class("dns-muted")

        self._hostname_entry = Gtk.Entry()
        self._hostname_entry.set_placeholder_text("family.adguard-dns.com")
        self._hostname_entry.add_css_class("password-entry")
        self._hostname_entry.connect("changed", self._on_hostname_changed)

        self._providers_expander = Gtk.Expander(label="Providers")
        self._providers_expander.set_expanded(False)
        self._providers_expander.add_css_class("dns-expander")

        providers_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        providers_list.set_margin_top(6)

        for key, preset in DNS_PRESETS.items():
            hostname = preset.get("dot_hostname")
            if not hostname:
                continue

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.set_hexpand(True)
            row.add_css_class("dns-provider-item")

            check = Gtk.Image.new_from_icon_name("object-select-symbolic")
            check.set_pixel_size(14)
            check.set_visible(False)

            name_label = Gtk.Label(label=preset["label"])
            name_label.set_halign(Gtk.Align.START)
            name_label.set_hexpand(True)
            name_label.add_css_class("dns-provider-name")

            host_sub = Gtk.Label(label=hostname)
            host_sub.set_halign(Gtk.Align.END)
            host_sub.add_css_class("dns-muted")

            row.append(name_label)
            row.append(host_sub)
            row.append(check)

            click = Gtk.GestureClick()
            click.connect("released", lambda *_, k=key: self._select_provider_preset(k))
            row.add_controller(click)
            self._provider_rows[key] = row
            self._provider_checks[key] = check
            providers_list.append(row)

        self._providers_expander.set_child(providers_list)

        self._hostname_box.append(host_label)
        self._hostname_box.append(self._hostname_entry)
        self._hostname_box.append(self._providers_expander)
        section.append(self._hostname_box)

        return section

    def _build_advanced_expander(self) -> Gtk.Expander:
        self._advanced_expander = Gtk.Expander(label="Advanced")
        self._advanced_expander.set_expanded(False)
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

    def _on_mode_toggled(self, button: Gtk.CheckButton, mode: int):
        if self._is_updating_controls or not button.get_active():
            return
        self._dot_mode = mode
        if mode in (DOT_MODE_OPPORTUNISTIC, DOT_MODE_STRICT):
            self._ignore_auto_switch.set_active(True)
        self._sync_mode_ui()

    def _sync_mode_ui(self):
        is_hostname_mode = self._dot_mode == DOT_MODE_STRICT
        self._hostname_box.set_visible(is_hostname_mode)
        if not is_hostname_mode:
            self._providers_expander.set_expanded(False)

    def _highlight_provider(self, active_key: str | None):
        for key, row in self._provider_rows.items():
            is_active = key == active_key
            check = self._provider_checks[key]
            check.set_visible(is_active)
            if is_active:
                row.add_css_class("dns-provider-item-active")
            else:
                row.remove_css_class("dns-provider-item-active")

    def _on_hostname_changed(self, entry: Gtk.Entry):
        if self._is_updating_controls:
            return
        matched_key, _ = find_preset_for_hostname(entry.get_text())
        self._highlight_provider(matched_key)

    def _select_provider_preset(self, key: str):
        preset = DNS_PRESETS.get(key)
        if not preset:
            return
        self._hostname_entry.set_text(preset.get("dot_hostname") or "")
        self._ipv4_entry.set_text(", ".join(preset["ipv4"]))
        self._ipv6_entry.set_text(", ".join(preset["ipv6"]))
        self._ignore_auto_switch.set_active(True)
        self._highlight_provider(key)
        self._providers_expander.set_expanded(False)

    def _set_busy(self, is_busy: bool):
        self._save_btn.set_sensitive(not is_busy)
        self._reset_btn.set_sensitive(not is_busy)
        self._refresh_btn.set_sensitive(not is_busy)
        self._spinner.set_visible(is_busy)
        if is_busy:
            self._spinner.start()
        else:
            self._spinner.stop()

    def _show_info_popup(self, message: str):
        DialogBox(self.parent, "", lambda _val: None).info(message)

    def _show_error_popup(self, message: str):
        DialogBox(self.parent, "", None).error(message)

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
        self._is_updating_controls = True

        conn = info.get("connection") or "Not connected"
        iface = info.get("device_interface")
        dot_mode = info.get("dot_mode", DOT_MODE_DEFAULT)

        self._conn_label.set_text(conn)
        self._badge_label.set_text(iface or "")

        self._status_sub.set_text(self._format_status_summary(info, dot_mode))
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

        self._mode_radios[self._dot_mode].set_active(True)
        matched_preset = info.get("preset")
        if not matched_preset:
            matched_preset, _ = find_preset_for_hostname(info.get("dot_hostname"))
        self._highlight_provider(matched_preset)
        self._is_updating_controls = False
        self._sync_mode_ui()
        return False

    @classmethod
    def _format_status_summary(cls, info: dict, dot_mode: int) -> str:
        preset_key = info.get("preset")
        dot_hostname = info.get("dot_hostname")

        if preset_key and preset_key in DNS_PRESETS:
            primary = DNS_PRESETS[preset_key]["label"]
        elif dot_hostname:
            primary = dot_hostname
        else:
            servers = cls._extract_active_servers(info)
            primary = ", ".join(servers[:2]) if servers else "Automatic (DHCP)"

        if dot_mode == DOT_MODE_STRICT:
            return f"{primary} · Private DNS"
        if dot_mode == DOT_MODE_OPPORTUNISTIC:
            return f"{primary} · Auto DoT"
        return primary

    @staticmethod
    def _extract_active_servers(info: dict) -> list[str]:
        servers: list[str] = []
        iface = info.get("device_interface")
        for entry in info.get("manager_config") or []:
            if iface and entry.get("interface") and entry.get("interface") != iface:
                continue
            for server in entry.get("nameservers") or []:
                address, _ = extract_dns_entry(str(server))
                if address and address not in servers:
                    servers.append(address)
        if servers:
            return servers
        return list(info.get("ipv4_dns") or []) + list(info.get("ipv6_dns") or [])

    def _on_save_clicked(self):
        raw_v4 = self._ipv4_entry.get_text().strip()
        raw_v6 = self._ipv6_entry.get_text().strip()
        raw_host = self._hostname_entry.get_text().strip()
        raw_priority = self._priority_entry.get_text().strip() or None
        raw_search = self._search_entry.get_text().strip()
        ignore_auto = self._ignore_auto_switch.get_active()

        if self._dot_mode == DOT_MODE_OFF and not raw_v4 and not raw_v6:
            self._on_reset_clicked()
            return

        try:
            v4_servers, extra_v6 = validate_dns_servers(split_dns_tokens(raw_v4))
            extra_v4, v6_servers = validate_dns_servers(split_dns_tokens(raw_v6))
            v4_servers = list(dict.fromkeys(v4_servers + extra_v4))
            v6_servers = list(dict.fromkeys(v6_servers + extra_v6))
            hostname = (
                validate_dot_hostname(raw_host) if self._dot_mode == DOT_MODE_STRICT else None
            )
        except ValueError as error:
            self._show_error_popup(str(error))
            return

        if self._dot_mode == DOT_MODE_STRICT and not hostname:
            self._show_error_popup("Enter a Private DNS provider hostname.")
            return

        if self._dot_mode == DOT_MODE_STRICT and hostname:
            _, preset = find_preset_for_hostname(hostname)
            if preset and not v4_servers and not v6_servers:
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
                return
            self._enable_resolved_then_save(payload, password)

        DialogBox(self.parent, "", on_decision).private_dns_setup(current_mode)

    def _show_loading(self, message: str):
        self._close_loading()
        self._loading_dialog = DialogBox(self.parent, "", None).loading(message)

    def _update_loading(self, message: str) -> bool:
        if getattr(self, "_loading_dialog", None):
            self._loading_dialog.update_loading(message)
        return False

    def _close_loading(self):
        dialog = getattr(self, "_loading_dialog", None)
        if dialog:
            dialog.close()
            self._loading_dialog = None

    def _enable_resolved_then_save(self, payload: dict, password: str):
        self._set_busy(True)
        self._show_loading("Enabling systemd-resolved...")

        def worker():
            setup_result = enable_systemd_resolved(password)
            if not setup_result.get("success"):
                GLib.idle_add(self._on_action_complete, setup_result)
                return

            GLib.idle_add(self._update_loading, "Restarting NetworkManager...")

            for _ in range(30):
                plugin_ready = NetworkManager.dns_plugin_mode() == "systemd-resolved"
                active = NetworkManager.get_active_network_info()
                if plugin_ready and active.connection:
                    break
                time.sleep(0.5)

            GLib.idle_add(self._update_loading, "Applying DNS settings...")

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
        self._show_loading("Applying DNS settings...")

        def worker():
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

    def _on_reset_clicked(self):
        self._set_busy(True)
        self._show_loading("Resetting DNS to automatic...")

        def worker():
            result = NetworkManager.reset_dns(
                connection=self._current_info.get("connection") or None
            )
            GLib.idle_add(self._on_action_complete, result)

        threading.Thread(target=worker, daemon=True).start()

    def _on_action_complete(self, result: dict) -> bool:
        self._close_loading()
        self._set_busy(False)
        if result.get("success"):
            message = result.get("message") or "DNS settings updated"
            if result.get("warning"):
                message = f"{message}\n{result['warning']}"
            self._show_info_popup(message)
            self.refresh()
        else:
            self._show_error_popup(result.get("message") or "DNS update failed")
        return False
