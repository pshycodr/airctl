import subprocess
import unittest
from unittest.mock import MagicMock, patch

from airctl.utils.resolved_setup import enable_systemd_resolved


class ResolvedSetupTest(unittest.TestCase):
    @patch("airctl.utils.resolved_setup.shutil.which", return_value="/usr/bin/sudo")
    @patch("airctl.utils.resolved_setup.subprocess.run")
    def test_sudo_success_passes_password_on_stdin(self, mock_run, _mock_which):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        result = enable_systemd_resolved("secret")

        self.assertTrue(result["success"])
        args, kwargs = mock_run.call_args
        self.assertEqual(args[0][:4], ["/usr/bin/sudo", "-S", "-k", "-p"])
        self.assertEqual(kwargs["input"], "secret\n")

    @patch("airctl.utils.resolved_setup.shutil.which", return_value="/usr/bin/sudo")
    @patch("airctl.utils.resolved_setup.subprocess.run")
    def test_sudo_incorrect_password(self, mock_run, _mock_which):
        mock_run.return_value = MagicMock(
            returncode=1,
            stdout="",
            stderr="Sorry, try again.\nsudo: 1 incorrect password attempt",
        )
        result = enable_systemd_resolved("wrong")
        self.assertFalse(result["success"])
        self.assertIn("Incorrect password", result["message"])

    @patch("airctl.utils.resolved_setup.shutil.which", return_value=None)
    def test_missing_sudo(self, _mock_which):
        result = enable_systemd_resolved("secret")
        self.assertFalse(result["success"])
        self.assertIn("sudo is not available", result["message"])

    @patch("airctl.utils.resolved_setup.shutil.which", return_value="/usr/bin/pkexec")
    @patch("airctl.utils.resolved_setup.subprocess.run")
    def test_pkexec_cancelled_exit_126(self, mock_run, _mock_which):
        mock_run.return_value = MagicMock(returncode=126, stdout="", stderr="")
        result = enable_systemd_resolved()
        self.assertFalse(result["success"])
        self.assertTrue(result.get("cancelled"))
        self.assertEqual(result["message"], "Setup cancelled.")

    @patch("airctl.utils.resolved_setup.shutil.which", return_value="/usr/bin/pkexec")
    @patch("airctl.utils.resolved_setup.subprocess.run")
    def test_pkexec_no_agent_exit_127(self, mock_run, _mock_which):
        mock_run.return_value = MagicMock(
            returncode=127,
            stdout="",
            stderr="Error executing command as another user: Not authorized",
        )
        result = enable_systemd_resolved()
        self.assertFalse(result["success"])
        self.assertIn("no graphical polkit agent", result["message"].lower())

    @patch("airctl.utils.resolved_setup.shutil.which", return_value="/usr/bin/sudo")
    @patch(
        "airctl.utils.resolved_setup.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd="sudo", timeout=120),
    )
    def test_timeout_handled(self, _mock_run, _mock_which):
        result = enable_systemd_resolved("secret")
        self.assertFalse(result["success"])
        self.assertIn("Timed out", result["message"])


if __name__ == "__main__":
    unittest.main()
