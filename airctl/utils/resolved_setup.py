import shutil
import subprocess

SETUP_COMMAND = (
    "mkdir -p /etc/NetworkManager/conf.d && "
    "printf '[main]\\ndns=systemd-resolved\\n' > /etc/NetworkManager/conf.d/dns.conf && "
    "systemctl enable --now systemd-resolved && "
    "systemctl restart NetworkManager"
)


def _run_with_sudo(password: str) -> dict:
    sudo = shutil.which("sudo")
    if not sudo:
        return {
            "success": False,
            "message": "sudo is not available. Enable systemd-resolved manually.",
        }

    try:
        completed = subprocess.run(
            [sudo, "-S", "-k", "-p", "", "sh", "-c", SETUP_COMMAND],
            input=f"{password}\n",
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"success": False, "message": "Timed out waiting for systemd-resolved setup."}
    except Exception as error:
        return {"success": False, "message": f"Failed to run setup: {error}"}

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        lowered = detail.lower()
        if (
            "incorrect password" in lowered
            or "sorry, try again" in lowered
            or "authentication failure" in lowered
        ):
            return {"success": False, "message": "Incorrect password. Please try again."}
        message = (
            f"Failed to enable systemd-resolved: {detail}"
            if detail
            else "Failed to enable systemd-resolved."
        )
        return {"success": False, "message": message}

    return {"success": True, "message": "Enabled systemd-resolved."}


def enable_systemd_resolved(password: str | None = None) -> dict:
    if password is not None:
        return _run_with_sudo(password)

    pkexec = shutil.which("pkexec")
    if not pkexec:
        return {
            "success": False,
            "message": (
                "pkexec is not available. Enable systemd-resolved manually by writing "
                "'[main]\\ndns=systemd-resolved' to /etc/NetworkManager/conf.d/dns.conf, "
                "enabling systemd-resolved, and restarting NetworkManager."
            ),
        }

    try:
        completed = subprocess.run(
            [pkexec, "sh", "-c", SETUP_COMMAND],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
            start_new_session=True,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"success": False, "message": "Timed out waiting for systemd-resolved setup."}
    except Exception as error:
        return {"success": False, "message": f"Failed to run setup: {error}"}

    if completed.returncode == 126:
        return {"success": False, "cancelled": True, "message": "Setup cancelled."}

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        lowered = detail.lower()
        if (
            "no authentication agent" in lowered
            or "error executing command" in lowered
            or "not authorized" in lowered
            or completed.returncode == 127
        ):
            return {
                "success": False,
                "message": (
                    "Could not open a password prompt (no graphical polkit agent running). "
                    "Run this in a terminal once:\n"
                    "printf '[main]\\ndns=systemd-resolved\\n' | "
                    "sudo tee /etc/NetworkManager/conf.d/dns.conf && "
                    "sudo systemctl enable --now systemd-resolved && "
                    "sudo systemctl restart NetworkManager"
                ),
            }
        message = (
            f"Failed to enable systemd-resolved: {detail}"
            if detail
            else "Failed to enable systemd-resolved."
        )
        return {"success": False, "message": message}

    return {"success": True, "message": "Enabled systemd-resolved."}
