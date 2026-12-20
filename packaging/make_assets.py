"""Render the WinCare icon as PNG tiles (MSIX) and ICO (executable) without dependencies.

Usage: python packaging/make_assets.py  ->  build/assets/*.png, build/wincare.ico
"""

import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLUE = (39, 99, 232)
# The letter "W" as four strokes in unit coordinates.
STROKES = (
    ((0.22, 0.29), (0.36, 0.72)), ((0.36, 0.72), (0.50, 0.40)),
    ((0.50, 0.40), (0.64, 0.72)), ((0.64, 0.72), (0.78, 0.29)),
)
SAMPLES = 3


def _distance(px: float, py: float, a: tuple, b: tuple) -> float:
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _inside_rounded(u: float, v: float, radius: float = 0.2) -> bool:
    cx = min(max(u, radius), 1 - radius)
    cy = min(max(v, radius), 1 - radius)
    return math.hypot(u - cx, v - cy) <= radius


def render(size: int) -> bytes:
    """Return a PNG of the icon at the given square size."""
    rows = bytearray()
    stroke = 0.075
    for y in range(size):
        rows.append(0)
        for x in range(size):
            shape = letter = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    u = (x + (sx + 0.5) / SAMPLES) / size
                    v = (y + (sy + 0.5) / SAMPLES) / size
                    if _inside_rounded(u, v):
                        shape += 1
                        if min(_distance(u, v, a, b) for a, b in STROKES) <= stroke:
                            letter += 1
            total = SAMPLES * SAMPLES
            mix = letter / shape if shape else 0
            rgb = [round(c + (255 - c) * mix) for c in BLUE]
            rows.extend((*rgb, round(255 * shape / total)))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(
            ">I", zlib.crc32(kind + data) & 0xFFFFFFFF
        )

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")
    )


def ico(images: dict[int, bytes]) -> bytes:
    """Pack PNG images into a Windows .ico container (PNG-compressed entries)."""
    offset = 6 + 16 * len(images)
    entries, payload = b"", b""
    for size, data in sorted(images.items()):
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        payload += data
        offset += len(data)
    return struct.pack("<HHH", 0, 1, len(images)) + entries + payload


def main() -> None:
    assets = ROOT / "build" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name, size in (
        ("StoreLogo.png", 50), ("Square44x44Logo.png", 44), ("Square150x150Logo.png", 150),
    ):
        (assets / name).write_bytes(render(size))
    icon = ico({size: render(size) for size in (16, 32, 48, 256)})
    (ROOT / "build" / "wincare.ico").write_bytes(icon)
    print(f"Assets written to {assets} and build/wincare.ico")


if __name__ == "__main__":
    main()
