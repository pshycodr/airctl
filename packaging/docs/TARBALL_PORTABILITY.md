# Tarball Portability Notes (`airctl-<version>-linux-x86_64.tar.gz`)

The release tarball contains a prebuilt Nuitka `--onefile` binary compiled in an
`archlinux:base-devel` container. Prefer native packages (`.deb`, `.rpm`, AUR
`airctl` / `airctl-git`, or Flatpak) when available for your distribution.

## Why built on Arch instead of Ubuntu 24.04

Ubuntu 24.04 (`noble`) does not ship `gtk4-layer-shell` (`gir1.2-gtk4layershell-1.0`),
so an Ubuntu-built binary cannot bundle `Gtk4LayerShell-1.0.typelib` and its
`Gtk-4.0.typelib` (GTK 4.14) does not match Arch's GTK 4.18+ ABI. Building in
`archlinux:base-devel` ensures `airctl.bin` and `airctl-bin` include Wayland layer-shell
support on Arch-based distributions.

## Requirements & Limits

- **glibc:** Built against the builder's `glibc` (Arch Linux rolling). Older LTS
  distributions with an older `glibc` will fail to start the binary; use `.deb`,
  `.rpm`, or Flatpak on those systems.
- **Host shared libraries (not bundled):** `libgtk-4.so.1` (`gtk4`),
  `libgtk4-layer-shell.so.0` (`gtk4-layer-shell`), `libglib-2.0.so.0` /
  `libgirepository-2.0.so.0` (`glib2`), plus a running `NetworkManager` daemon on
  the system D-Bus.
- **Typelib ABI:** Nuitka bundles `.typelib` files from the build container;
  major GTK/GLib mismatches on the host can cause runtime warnings or errors.
- **`/tmp` mounted `noexec`:** Nuitka `--onefile` extracts its payload into a
  temporary directory at launch. If `/tmp` is mounted `noexec`, set `TMPDIR` to an
  executable directory before running `airctl`.
- **Elevated DNS setup:** Switching NetworkManager to `systemd-resolved` uses a
  password prompt inside the GTK modal or CLI (`sudo`).

## Release Checksums

GitHub Release `v0.5.2` does not include `.tar.gz` or `SHA256SUMS` assets. Those
artifacts are generated starting from the next release cut after `dev-packaging`
is merged. Verify downloads with:

```bash
sha256sum -c SHA256SUMS
```
