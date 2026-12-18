import os
import unittest
from unittest.mock import MagicMock, patch

from airctl.window import overlay


class OverlayFallbackTest(unittest.TestCase):
    def test_noop_when_layer_shell_missing(self):
        window = MagicMock()
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}):
            with patch.object(overlay, "Gtk4LayerShell", None):
                overlay.setup_overlay_window(window)

        window.set_decorated.assert_not_called()
        window.set_resizable.assert_not_called()

    def test_noop_when_layer_shell_unsupported(self):
        window = MagicMock()
        fake_shell = MagicMock()
        fake_shell.is_supported.return_value = False
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}):
            with patch.object(overlay, "Gtk4LayerShell", fake_shell):
                overlay.setup_overlay_window(window)

        window.set_decorated.assert_not_called()
        window.set_resizable.assert_not_called()
        fake_shell.init_for_window.assert_not_called()


if __name__ == "__main__":
    unittest.main()
