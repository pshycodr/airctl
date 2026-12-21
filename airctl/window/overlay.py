import os

import gi

try:
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk4LayerShell
except (ValueError, ImportError):
    Gtk4LayerShell = None


def setup_overlay_window(window):
    is_wayland = os.environ.get("XDG_SESSION_TYPE") == "wayland"

    if not is_wayland:
        return

    window.set_decorated(False)
    window.set_resizable(False)

    if Gtk4LayerShell is None or not Gtk4LayerShell.is_supported():
        return

    Gtk4LayerShell.init_for_window(window)

    Gtk4LayerShell.set_layer(
        window,
        Gtk4LayerShell.Layer.OVERLAY,
    )

    Gtk4LayerShell.set_keyboard_mode(
        window,
        Gtk4LayerShell.KeyboardMode.EXCLUSIVE,
    )

    Gtk4LayerShell.set_anchor(
        window,
        Gtk4LayerShell.Edge.TOP,
        True,
    )

    Gtk4LayerShell.set_anchor(
        window,
        Gtk4LayerShell.Edge.RIGHT,
        True,
    )

    Gtk4LayerShell.set_margin(
        window,
        Gtk4LayerShell.Edge.TOP,
        20,
    )

    Gtk4LayerShell.set_margin(
        window,
        Gtk4LayerShell.Edge.RIGHT,
        20,
    )
