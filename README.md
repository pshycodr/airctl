<div align="center">
  <img src="assets/banner.png" alt="Project Logo" width="full">

---

<br/>

  <p align="center">
    <i>A modern WiFi and DNS management tool for Linux built with GTK4 and Python.</i>
    <br/>
    <i>AIRCTL provides a clean interface to scan, connect, and manage wireless networks and Private DNS.</i>
  </p>

---

<br/>

[![GitHub stars](https://img.shields.io/github/stars/pshycodr/airctl?style=social)](https://github.com/pshycodr/airctl/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/pshycodr/airctl?style=social)](https://github.com/pshycodr/airctl/network/members)
[![GitHub watchers](https://img.shields.io/github/watchers/pshycodr/airctl?style=social)](https://github.com/pshycodr/airctl/watchers)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![GTK](https://img.shields.io/badge/GTK-4.0-green.svg)](https://www.gtk.org/)
[![Arch Linux](https://img.shields.io/badge/Arch-AUR-blue.svg)](https://aur.archlinux.org/packages/airctl-bin)
[![Downloads](https://img.shields.io/endpoint?url=https://badge.dl.aroy.site/%3Fuser=pshycodr%26repo=airctl%26asset=airctl.bin)](https://dl.aroy.site/pshycodr/airctl)

<p align="center">
  <img src="assets/demo-wifi.jpg" alt="AIRCTL Wi-Fi View" width="48%">
  &nbsp;&nbsp;
  <img src="assets/demo-dns.jpg" alt="AIRCTL Private DNS View" width="48%">
</p>

</div>

## Features

* Scan available WiFi networks
* Connect to secured and open networks with optional advanced settings (metered, proxy, static IPv4, MAC privacy, DHCP hostname)
* View detailed network information and run speed tests
* Configure custom DNS servers and encrypted **Private DNS (DNS-over-TLS)** with presets (AdGuard, AdGuard Family, AdGuard Unfiltered, Cloudflare, Quad9, Google)
* Guided `systemd-resolved` setup prompt when Private DNS requires it
* Manage saved connections, disconnect, and forget networks
* Auto-refresh network list
* Modern GTK4 interface with Wi-Fi / DNS navigation pill
* Powerful command-line interface (`airctl -h`)
* Native packages for Arch (AUR), Ubuntu/Debian (`.deb`), Fedora (`.rpm`), Flatpak, and Linux `.tar.gz`

## Installation

### Arch Linux (AUR)

```bash
# Prebuilt binary (recommended)
yay -S airctl-bin

# Build native Python package from release source
yay -S airctl

# Build latest git commit
yay -S airctl-git
```

### Ubuntu 24.04 LTS / Debian 13 (`.deb`)

Download the `.deb` for your distribution from the [GitHub Releases](https://github.com/pshycodr/airctl/releases) page:

```bash
sudo apt install ./airctl_*.deb
```

### Fedora 44 / 45 (`.rpm`)

Download the `.rpm` matching your Fedora release from the [GitHub Releases](https://github.com/pshycodr/airctl/releases) page:

```bash
sudo dnf install ./airctl-*.noarch.rpm
```

### Flatpak

Download `io.github.pshycodr.airctl-x86_64.flatpak` from the [GitHub Releases](https://github.com/pshycodr/airctl/releases) page:

```bash
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user ./io.github.pshycodr.airctl-x86_64.flatpak

# Run GUI / CLI
flatpak run io.github.pshycodr.airctl
flatpak run --command=airctl io.github.pshycodr.airctl status
```

### Portable Tarball (`.tar.gz`)

Download the tarball and `SHA256SUMS` from the [GitHub Releases](https://github.com/pshycodr/airctl/releases) page:

```bash
sha256sum -c --ignore-missing SHA256SUMS
tar -xzf airctl-*-linux-x86_64.tar.gz
cd airctl-*-linux-x86_64
./bin/airctl -h
```

After installation via AUR, `.deb`, or `.rpm`, launch Airctl from your app launcher or run:

```bash
airctl
```

---

### From Source

Clone the repository:

```bash
git clone https://github.com/pshycodr/airctl.git
cd airctl
```

Install dependencies using uv:

```bash
uv sync
```

Run the application:

```bash
uv run airctl/main.py
```

Build the application

```bash
# activate the venv
source .venv/bin/activate

# run the build script
./scripts/build.sh
```

## Requirements

* Python 3.12 or higher
* GTK 4 & PyGObject
* NetworkManager (D-Bus interface)
* `systemd-resolved` (optional; required only for encrypted Private DNS / DNS-over-TLS)
* `gtk4-layer-shell` (optional; enables Wayland layer-shell overlay behavior)

## Usage

### GUI Mode

Launch AIRCTL and switch between **Wi-Fi** and **DNS** using the bottom navigation pill.

* Toggle WiFi on or off using the switch at the top.
* The connected network appears as a highlighted card; available networks are listed below.
* Click any network to connect (expand **Advanced options** for metered, proxy, IPv4, privacy, or hostname settings).
* On the **DNS** tab, choose **Off**, **Automatic**, or **Private DNS** (with built-in provider presets or a custom DoT hostname).

### CLI Mode

AIRCTL includes a command-line interface for managing WiFi and DNS settings:

```bash
airctl <command> [options]

# list all commands
airctl -h

# DNS examples
airctl dns show
airctl dns providers
airctl dns set adguard-family --dot
airctl dns reset
```

## Dependencies

* PyGObject (gi)
* dbus-next
* rich (for CLI output)
* speedtest-cli (for speed tests)

All dependencies are defined in `pyproject.toml` and handled via `uv`.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.

## License

This project is licensed under the GPL-3.0 License. See the [LICENSE](LICENSE) file for details.

## Credits

Built by [pshycodr](https://github.com/pshycodr)

Special thanks to the NetworkManager team, GTK developers, and the open source community.

## Show Your Support

If you found this project useful, consider giving it a star ⭐

[![Star this repo](https://img.shields.io/github/stars/pshycodr/airctl?style=social)](https://github.com/pshycodr/airctl)

Found a bug or have a feature request? Open an issue on GitHub.
