import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from airctl.advanced_options import validate_password
from airctl.ui.advance_options import AdvancedOptionsBox


class DialogBox:
    def __init__(self, parent, ssid: str, callback):
        self.parent = parent
        self.ssid = ssid
        self.callback = callback
        self._shown = False
        self._build_base()

    def _build_base(self):
        self.dialog_window = Gtk.Window(
            title="",
            modal=True,
            transient_for=self.parent,
        )

        self.content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.content_box.set_margin_top(24)
        self.content_box.set_margin_bottom(24)
        self.content_box.set_margin_start(24)
        self.content_box.set_margin_end(24)

        self.dialog_window.set_child(self.content_box)
        self.dialog_window.set_size_request(400, -1)

    def password(self):
        if self._shown:
            return
        self._shown = True

        header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        title_label = Gtk.Label(label=f"Connect to {self.ssid}")
        title_label.set_halign(Gtk.Align.START)

        # subtitle_label = Gtk.Label(label="Enter the network password")
        # subtitle_label.set_halign(Gtk.Align.START)

        header_box.append(title_label)
        # header_box.append(subtitle_label)

        entry_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        entry_box.set_margin_top(8)

        entry_label = Gtk.Label(label="Password")
        entry_label.set_halign(Gtk.Align.START)

        entry = Gtk.PasswordEntry()
        entry.set_show_peek_icon(True)

        advanced = AdvancedOptionsBox()

        error_label = Gtk.Label()
        error_label.set_halign(Gtk.Align.START)
        error_label.set_wrap(True)
        error_label.set_visible(False)
        error_label.add_css_class("inline-error")

        entry_box.append(entry_label)
        entry_box.append(entry)

        buttons = Gtk.Box(spacing=12)
        buttons.set_halign(Gtk.Align.END)
        buttons.set_margin_top(16)

        finished = False

        def finish(value):
            nonlocal finished
            if finished:
                return
            finished = True
            self.dialog_window.destroy()
            self.callback(value)

        def clear_error():
            error_label.set_visible(False)

        def show_error(message):
            error_label.set_text(message)
            error_label.set_visible(True)

        def submit():
            clear_error()
            password = entry.get_text()

            try:
                validate_password(password)
            except ValueError as error:
                show_error(str(error))
                return

            try:
                options = advanced.get_options()
            except ValueError as error:
                advanced.set_expanded(True)
                show_error(str(error))
                return

            finish((password, options))

        def resize_for_advanced(expanded):
            if not expanded:
                return

            width = max(self.dialog_window.get_width(), 400)
            content_height = self.content_box.get_preferred_size().natural_size.height
            revealer_height = advanced.revealer.get_preferred_size().natural_size.height
            extra_height = advanced.expanded_height() if revealer_height == 0 else 0
            desired_height = max(
                self.dialog_window.get_height(),
                content_height + extra_height,
            )
            self.dialog_window.set_size_request(width, desired_height)

        advanced.set_change_callback(clear_error)
        advanced.set_expand_callback(resize_for_advanced)
        entry.connect("changed", lambda *_: clear_error())

        cancel = Gtk.Button(label="Cancel")
        cancel.set_size_request(100, -1)
        cancel.connect("clicked", lambda *_: finish(None))

        connect = Gtk.Button(label="Connect")
        connect.set_size_request(100, -1)
        connect.connect("clicked", lambda *_: submit())

        entry.connect("activate", lambda *_: submit())

        self.dialog_window.connect("close-request", lambda *_: finish(None))

        buttons.append(cancel)
        buttons.append(connect)

        self.content_box.append(header_box)
        self.content_box.append(entry_box)
        self.content_box.append(advanced)
        self.content_box.append(error_label)
        self.content_box.append(buttons)

        self.dialog_window.present()
        entry.grab_focus()

    def confirmation(self, message: str = "Are you sure?"):
        if self._shown:
            return
        self._shown = True

        header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        title_label = Gtk.Label(label=message)
        title_label.set_halign(Gtk.Align.START)
        title_label.set_wrap(True)
        title_label.set_max_width_chars(40)

        header_box.append(title_label)

        button_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        button_box.set_halign(Gtk.Align.END)
        button_box.set_margin_top(16)

        finished = False

        def finish(value):
            nonlocal finished
            if finished:
                return
            finished = True
            self.dialog_window.destroy()
            self.callback(value)

        no_button = Gtk.Button(label="No")
        no_button.set_size_request(100, -1)
        no_button.connect("clicked", lambda *_: finish(False))

        yes_button = Gtk.Button(label="Yes")
        yes_button.set_size_request(100, -1)
        yes_button.connect("clicked", lambda *_: finish(True))

        self.dialog_window.connect("close-request", lambda *_: finish(False))

        button_box.append(no_button)
        button_box.append(yes_button)

        self.content_box.append(header_box)
        self.content_box.append(button_box)

        self.dialog_window.present()
        yes_button.grab_focus()

    def error(self, message: str = "An error occurred"):
        if self._shown:
            return
        self._shown = True

        header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        icon = Gtk.Image()
        icon.set_from_icon_name("dialog-error-symbolic")
        icon.set_pixel_size(48)
        icon.set_margin_bottom(8)

        title_label = Gtk.Label(label="Error")
        title_label.set_halign(Gtk.Align.START)

        message_label = Gtk.Label(label=message)
        message_label.set_halign(Gtk.Align.START)
        message_label.set_wrap(True)
        message_label.set_max_width_chars(40)

        header_box.append(icon)
        header_box.append(title_label)
        header_box.append(message_label)

        button_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        button_box.set_halign(Gtk.Align.END)
        button_box.set_margin_top(16)

        finished = False

        def finish():
            nonlocal finished
            if finished:
                return
            finished = True
            self.dialog_window.destroy()
            if self.callback:
                self.callback(None)

        ok_button = Gtk.Button(label="OK")
        ok_button.set_size_request(100, -1)
        ok_button.connect("clicked", lambda *_: finish())

        self.dialog_window.connect("close-request", lambda *_: finish())

        button_box.append(ok_button)

        self.content_box.append(header_box)
        self.content_box.append(button_box)

        self.dialog_window.present()
        ok_button.grab_focus()

    def info(self, message: str = "Information"):
        if self._shown:
            return
        self._shown = True

        header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        icon = Gtk.Image()
        icon.set_from_icon_name("dialog-information-symbolic")
        icon.set_pixel_size(48)
        icon.set_margin_bottom(8)

        title_label = Gtk.Label(label="Information")
        title_label.set_halign(Gtk.Align.START)

        message_label = Gtk.Label(label=message)
        message_label.set_halign(Gtk.Align.START)
        message_label.set_wrap(True)
        message_label.set_max_width_chars(40)

        header_box.append(icon)
        header_box.append(title_label)
        header_box.append(message_label)

        button_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        button_box.set_halign(Gtk.Align.END)
        button_box.set_margin_top(16)

        finished = False

        def finish():
            nonlocal finished
            if finished:
                return
            finished = True
            self.dialog_window.destroy()
            if self.callback:
                self.callback(None)

        ok_button = Gtk.Button(label="OK")
        ok_button.set_size_request(100, -1)
        ok_button.connect("clicked", lambda *_: finish())

        self.dialog_window.connect("close-request", lambda *_: finish())

        button_box.append(ok_button)

        self.content_box.append(header_box)
        self.content_box.append(button_box)

        self.dialog_window.present()
        ok_button.grab_focus()

    def private_dns_setup(self, current_mode: str = "default"):
        if self._shown:
            return
        self._shown = True

        header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        title_label = Gtk.Label(label="Enable Private DNS?")
        title_label.set_halign(Gtk.Align.START)
        title_label.add_css_class("networks-title")

        header_box.append(title_label)

        entry_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        entry_box.set_margin_top(4)

        entry_label = Gtk.Label(label="Password")
        entry_label.set_halign(Gtk.Align.START)
        entry_label.add_css_class("dns-muted")

        password_entry = Gtk.PasswordEntry()
        password_entry.set_show_peek_icon(True)
        password_entry.add_css_class("password-entry")

        error_label = Gtk.Label()
        error_label.set_halign(Gtk.Align.START)
        error_label.set_visible(False)
        error_label.add_css_class("inline-error")

        entry_box.append(entry_label)
        entry_box.append(password_entry)
        entry_box.append(error_label)

        why_label = Gtk.Label(label="Why needed?")
        why_label.add_css_class("dns-why-label")

        why_expander = Gtk.Expander()
        why_expander.set_label_widget(why_label)
        why_expander.set_halign(Gtk.Align.START)
        why_expander.set_expanded(False)
        why_expander.add_css_class("dns-expander")
        why_expander.add_css_class("dns-why-expander")

        message_label = Gtk.Label(
            label=(
                f"Your system uses NetworkManager's '{current_mode}' DNS plugin, "
                "which does not support encrypted DNS-over-TLS.\n\n"
                "Airctl can switch it to systemd-resolved and restart NetworkManager."
            )
        )
        message_label.set_halign(Gtk.Align.START)
        message_label.set_wrap(True)
        message_label.set_max_width_chars(42)
        message_label.set_margin_top(6)
        message_label.add_css_class("dns-muted")
        why_expander.set_child(message_label)

        def resize_for_why(_expander, _param):
            if not why_expander.get_expanded():
                return
            width = max(self.dialog_window.get_width(), 400)
            content_height = self.content_box.get_preferred_size().natural_size.height
            extra = message_label.get_preferred_size().natural_size.height + 12
            desired_height = max(self.dialog_window.get_height(), content_height + extra)
            self.dialog_window.set_size_request(width, desired_height)

        why_expander.connect("notify::expanded", resize_for_why)

        button_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        button_box.set_halign(Gtk.Align.END)
        button_box.set_margin_top(8)

        finished = False

        def finish(value: str | None):
            nonlocal finished
            if finished:
                return
            finished = True
            self.dialog_window.destroy()
            if self.callback:
                self.callback(value)

        def submit():
            password = password_entry.get_text()
            if not password:
                error_label.set_text("Enter your password to continue.")
                error_label.set_visible(True)
                return
            finish(password)

        password_entry.connect("changed", lambda *_: error_label.set_visible(False))
        password_entry.connect("activate", lambda *_: submit())

        cancel_button = Gtk.Button(label="Cancel")
        cancel_button.add_css_class("dns-secondary-btn")
        cancel_button.connect("clicked", lambda *_: finish(None))

        enable_button = Gtk.Button(label="Enable systemd-resolved")
        enable_button.add_css_class("dns-primary-btn")
        enable_button.connect("clicked", lambda *_: submit())

        self.dialog_window.connect("close-request", lambda *_: finish(None))

        button_box.append(cancel_button)
        button_box.append(enable_button)

        self.content_box.append(header_box)
        self.content_box.append(entry_box)
        self.content_box.append(why_expander)
        self.content_box.append(button_box)

        self.dialog_window.present()
        password_entry.grab_focus()

    def loading(self, message: str = "Please wait..."):
        if self._shown:
            return self
        self._shown = True

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        row.set_valign(Gtk.Align.CENTER)

        spinner = Gtk.Spinner()
        spinner.set_size_request(24, 24)
        spinner.start()

        self._loading_label = Gtk.Label(label=message)
        self._loading_label.set_halign(Gtk.Align.START)
        self._loading_label.set_wrap(True)
        self._loading_label.set_max_width_chars(38)

        row.append(spinner)
        row.append(self._loading_label)

        self.content_box.append(row)
        self.dialog_window.set_deletable(False)
        self.dialog_window.present()
        return self

    def update_loading(self, message: str):
        if hasattr(self, "_loading_label"):
            self._loading_label.set_text(message)

    def close(self):
        if self.dialog_window:
            self.dialog_window.destroy()
