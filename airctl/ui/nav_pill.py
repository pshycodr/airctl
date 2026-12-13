from gi.repository import Gtk


class NavPill(Gtk.Box):
    def __init__(self, on_select):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self._on_select = on_select
        self._buttons: dict[str, Gtk.Button] = {}
        self._active_tab = "wifi"

        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.END)
        self.set_margin_bottom(14)
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.add_css_class("nav-pill")

        self._add_tab("wifi", "Wi-Fi", "network-wireless-symbolic", "nav-pill-tab-left")
        self._add_tab("dns", "DNS", "network-server-symbolic", "nav-pill-tab-right")
        self.set_active("wifi")

    def _add_tab(self, key: str, label: str, icon_name: str, side_class: str):
        button = Gtk.Button()
        button.add_css_class("nav-pill-tab")
        button.add_css_class(side_class)
        button.set_focusable(True)

        content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        content.set_halign(Gtk.Align.CENTER)

        icon = Gtk.Image.new_from_icon_name(icon_name)
        icon.set_pixel_size(14)

        text = Gtk.Label(label=label)
        text.add_css_class("nav-pill-label")

        content.append(icon)
        content.append(text)
        button.set_child(content)
        button.connect("clicked", lambda _btn, tab=key: self._handle_click(tab))

        self._buttons[key] = button
        self.append(button)

    def _handle_click(self, tab: str):
        if tab == self._active_tab:
            return
        self.set_active(tab)
        if self._on_select:
            self._on_select(tab)

    def set_active(self, tab: str):
        self._active_tab = tab
        for key, button in self._buttons.items():
            if key == tab:
                button.add_css_class("nav-pill-tab-active")
            else:
                button.remove_css_class("nav-pill-tab-active")

    @property
    def active_tab(self) -> str:
        return self._active_tab
