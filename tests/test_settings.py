import os
import unittest
from pathlib import Path
from unittest.mock import patch

from airctl.config import settings


class ConfigPathTest(unittest.TestCase):
    def test_uses_xdg_config_home_when_set(self):
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": "/tmp/custom-xdg"}):
            self.assertEqual(settings.get_config_dir(), Path("/tmp/custom-xdg/airctl"))

    def test_falls_back_to_dot_config(self):
        env = {k: v for k, v in os.environ.items() if k != "XDG_CONFIG_HOME"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(settings.get_config_dir(), Path.home() / ".config" / "airctl")


if __name__ == "__main__":
    unittest.main()
