from airctl.dbus.network_manager import NetworkManagerDBus
from airctl.dbus.network_manager.parsing import _band
from airctl.dbus.sync import DBusRunner
from airctl.models import ActiveNetwork

_fast_runner = DBusRunner()
_fast = NetworkManagerDBus()

_scan_runner = DBusRunner()
_scan = NetworkManagerDBus()

_action_runner = DBusRunner()
_action = NetworkManagerDBus()

for _runner, _manager in (
    (_fast_runner, _fast),
    (_scan_runner, _scan),
    (_action_runner, _action),
):
    _runner.add_shutdown_hook(_manager.close)


class NetworkManager:
    @staticmethod
    def is_networkmanager_running():
        try:
            return _fast_runner.call(_fast.is_running())
        except Exception:
            return False

    @staticmethod
    def wifi_status():
        try:
            return _fast_runner.call(_fast.wifi_status())
        except Exception:
            return False

    @staticmethod
    def toggle_wifi():
        try:
            return _fast_runner.call(_fast.toggle_wifi())
        except Exception:
            return False

    @staticmethod
    def scan_networks() -> list[dict]:
        try:
            return _scan_runner.call(_scan.scan_networks())
        except Exception:
            return []

    @staticmethod
    def connect_network(
        ssid: str,
        password: str | None = None,
        ifname: str | None = None,
        advanced_options: dict | None = None,
    ):
        try:
            return _action_runner.call(
                _action.connect_network(ssid, password, ifname, advanced_options)
            )
        except Exception as error:
            return {
                "success": False,
                "message": f"Error connecting to {ssid}: {error}",
            }

    @staticmethod
    def disconnect_network():
        try:
            return _fast_runner.call(_fast.disconnect_network())
        except Exception as error:
            return {"success": False, "message": f"Error disconnecting: {error}"}

    @staticmethod
    def force_rescan(delay: float = 2.0):
        try:
            return _action_runner.call(_action.force_rescan(delay))
        except Exception as error:
            return {"success": False, "message": f"Error rescanning: {error}"}

    @staticmethod
    def _check_known_network(ssid: str) -> bool:
        try:
            return _fast_runner.call(_fast.check_known_network(ssid))
        except Exception:
            return False

    @staticmethod
    def get_network_info(ssid: str):
        try:
            return _fast_runner.call(_fast.get_network_info(ssid))
        except Exception:
            return None

    @staticmethod
    def get_active_network_info() -> ActiveNetwork:
        try:
            return _fast_runner.call(_fast.get_active_network_info())
        except Exception:
            return ActiveNetwork()

    @staticmethod
    def forget_network(ssid: str):
        try:
            return _fast_runner.call(_fast.forget_network(ssid))
        except Exception as error:
            return {
                "success": False,
                "message": f"Error while deleting the network: {error}",
            }

    @staticmethod
    def _get_frequency(freq) -> str:
        return _band(freq)

    @staticmethod
    def dns_plugin_mode() -> str:
        try:
            return _fast_runner.call(_fast.dns_plugin_mode())
        except Exception:
            return "unknown"

    @staticmethod
    def get_dns(connection: str | None = None) -> dict:
        try:
            return _fast_runner.call(_fast.get_dns(connection))
        except Exception as error:
            return {
                "connection": connection,
                "is_active": False,
                "ipv4_dns": [],
                "ipv6_dns": [],
                "ignore_auto": False,
                "dot_mode": -1,
                "dot_label": "default",
                "dot_hostname": None,
                "plugin_mode": "unknown",
                "rc_manager": "unknown",
                "manager_config": [],
                "error": str(error),
            }

    @staticmethod
    def set_dns(
        servers_v4: list[str] | None = None,
        servers_v6: list[str] | None = None,
        *,
        dot: int | str | None = None,
        dot_hostname: str | None = None,
        ignore_auto: bool = True,
        dns_priority: int | str | None = -1,
        dns_search: list[str] | str | None = None,
        connection: str | None = None,
        allow_local: bool = False,
    ) -> dict:
        try:
            return _action_runner.call(
                _action.set_dns(
                    servers_v4,
                    servers_v6,
                    dot=dot,
                    dot_hostname=dot_hostname,
                    ignore_auto=ignore_auto,
                    dns_priority=dns_priority,
                    dns_search=dns_search,
                    connection=connection,
                    allow_local=allow_local,
                )
            )
        except Exception as error:
            return {"success": False, "message": str(error)}

    @staticmethod
    def reset_dns(connection: str | None = None) -> dict:
        try:
            return _action_runner.call(_action.reset_dns(connection))
        except Exception as error:
            return {"success": False, "message": str(error)}
