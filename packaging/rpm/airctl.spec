Name:           airctl
Version:        0.6.0
Release:        1%{?dist}
Summary:        Modern WiFi and DNS management tool for Linux

License:        GPL-3.0-only
URL:            https://github.com/pshycodr/airctl
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

BuildRequires:  pyproject-rpm-macros
BuildRequires:  python3-devel
BuildRequires:  python3-pip
BuildRequires:  python3-setuptools
BuildRequires:  desktop-file-utils
BuildRequires:  appstream
BuildRequires:  python3-dbus-next
BuildRequires:  python3-gobject
BuildRequires:  python3-rich
BuildRequires:  python3-speedtest-cli
BuildRequires:  gtk4
BuildRequires:  gobject-introspection
BuildRequires:  xorg-x11-server-Xvfb

Requires:       gtk4
Requires:       gobject-introspection
Requires:       NetworkManager
Requires:       adwaita-icon-theme

Recommends:     gtk4-layer-shell
Recommends:     polkit
Recommends:     xdg-utils

%description
Airctl is a lightweight GTK4 and command-line manager for WiFi networks and
DNS settings powered by NetworkManager over D-Bus. It supports scanning,
connecting, managing saved profiles, running speed tests, and configuring
custom or encrypted Private DNS (DNS-over-TLS).

%prep
%autosetup

%generate_buildrequires
%pyproject_buildrequires

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files -l airctl

install -Dm644 assets/airctl.desktop %{buildroot}%{_datadir}/applications/airctl.desktop
install -Dm644 packaging/metainfo/io.github.pshycodr.airctl.metainfo.xml %{buildroot}%{_datadir}/metainfo/io.github.pshycodr.airctl.metainfo.xml

for dir in assets/icons/hicolor/*/apps; do
  size="$(basename "$(dirname "$dir")")"
  install -Dm644 "$dir/airctl.png" "%{buildroot}%{_datadir}/icons/hicolor/${size}/apps/airctl.png"
done

%check
Xvfb :99 -screen 0 1024x768x24 >/dev/null 2>&1 &
XVFB_PID=$!
trap "kill $XVFB_PID 2>/dev/null || true" EXIT
export DISPLAY=:99
%pyproject_check_import
kill $XVFB_PID 2>/dev/null || true
trap - EXIT
python3 -m unittest discover -s tests -v
desktop-file-validate %{buildroot}%{_datadir}/applications/airctl.desktop
appstreamcli validate --no-net %{buildroot}%{_datadir}/metainfo/io.github.pshycodr.airctl.metainfo.xml

%files -f %{pyproject_files}
%doc README.md
%{_bindir}/airctl
%{_datadir}/applications/airctl.desktop
%{_datadir}/metainfo/io.github.pshycodr.airctl.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/airctl.png

%changelog
* Mon Dec 21 2026 pshycodr <https://github.com/pshycodr/airctl> - 0.6.0-1
- Release v0.6.0.

* Mon Dec 21 2026 pshycodr <https://github.com/pshycodr/airctl> - 0.5.2-1
- Initial RPM packaging release.
