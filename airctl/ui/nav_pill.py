from gi.repository import Gtk


class NavPill(Gtk.Box):
    def __init__(self, on_select):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._on_select = on_select
        self._tabs: dict[str, Gtk.Box] = {}
        self._active_tab = "wifi"

        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.END)
        self.set_margin_bottom(14)
        self.add_css_class("nav-pill")

        self._add_tab("wifi", "Wi-Fi", "network-wireless-symbolic", "nav-pill-tab-left")
        self._add_tab("dns", "DNS", "network-server-symbolic", "nav-pill-tab-right")
        self.set_active("wifi")

    def _add_tab(self, key: str, label: str, icon_name: str, side_class: str):
        tab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        tab.set_halign(Gtk.Align.CENTER)
        tab.set_valign(Gtk.Align.CENTER)
        tab.add_css_class("nav-pill-tab")
        tab.add_css_class(side_class)

        icon = Gtk.Image.new_from_icon_name(icon_name)
        icon.set_pixel_size(16)
        icon.add_css_class("nav-pill-icon")

        text = Gtk.Label(label=label)
        text.add_css_class("nav-pill-label")

        tab.append(icon)
        tab.append(text)

        click = Gtk.GestureClick()
        click.connect("released", lambda *_args, t=key: self._handle_click(t))
        tab.add_controller(click)

        self._tabs[key] = tab
        self.append(tab)

    def _handle_click(self, tab: str):
        if tab == self._active_tab:
            return
        self.set_active(tab)
        if self._on_select:
            self._on_select(tab)

    def set_active(self, tab: str):
        self._active_tab = tab
        for key, widget in self._tabs.items():
            if key == tab:
                widget.add_css_class("nav-pill-tab-active")
            else:
                widget.remove_css_class("nav-pill-tab-active")

    @property
    def active_tab(self) -> str:
        return self._active_tab
