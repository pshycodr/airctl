#!/usr/bin/env python3
from pathlib import Path

from PIL import Image

ICON_SIZES = (16, 24, 32, 48, 64, 128, 256, 512)


def generate_icons(source_path: Path, output_root: Path) -> None:
    with Image.open(source_path) as image:
        rgba = image.convert("RGBA")
        side = max(rgba.width, rgba.height)
        canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        offset_x = (side - rgba.width) // 2
        offset_y = (side - rgba.height) // 2
        canvas.paste(rgba, (offset_x, offset_y), rgba)

    for size in ICON_SIZES:
        if size > side:
            continue
        target_dir = output_root / f"{size}x{size}" / "apps"
        target_dir.mkdir(parents=True, exist_ok=True)
        resized = canvas.resize((size, size), Image.Resampling.LANCZOS)
        resized.save(target_dir / "airctl.png", format="PNG", optimize=True)


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    source_path = repo_root / "assets" / "airctl.png"
    output_root = repo_root / "assets" / "icons" / "hicolor"
    generate_icons(source_path, output_root)
    print(f"Generated hicolor icons under {output_root}")


if __name__ == "__main__":
    main()
