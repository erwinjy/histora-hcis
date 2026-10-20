"""Generate the Tauri icon set (icons/icon.ico + PNGs) with the standard library only.

Why: `npx tauri build` on this machine compiled the whole Rust/Tauri tree
(tauri 2.12.1) and then failed with the measured error
    `src-tauri/icons/icon.ico` not found; required for generating a Windows
    Resource file during tauri-build
This script produces a real, valid multi-size .ico so the bundle step can run.
No Pillow / no network / no image libs: ICO and PNG containers are written by hand.

run:  "<python>" tools/make_icons.py
"""
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src-tauri" / "icons"
OUT.mkdir(parents=True, exist_ok=True)

INK = (20, 23, 28)          # near-black
PAPER = (247, 244, 238)     # archival paper
ACCENT = (122, 47, 29)      # --accent
TEAL = (28, 79, 87)         # --accent-2


def pixel(x: int, y: int, size: int):
    """HCIS mark: paper ground, accent bracket (evidence), ink glyph bars."""
    u, v = x / size, y / size
    # ground
    r, g, b = PAPER
    # accent left rule = the "original text" margin bar
    if 0.10 <= u <= 0.19:
        r, g, b = ACCENT
    # top/bottom brackets
    if (0.10 <= v <= 0.19 and 0.10 <= u <= 0.62) or (0.81 <= v <= 0.90 and 0.10 <= u <= 0.62):
        r, g, b = ACCENT
    # three "text lines"
    for (y0, y1, x1) in ((0.30, 0.38, 0.86), (0.46, 0.54, 0.74), (0.62, 0.70, 0.80)):
        if y0 <= v <= y1 and 0.28 <= u <= x1:
            r, g, b = INK
    # teal dot = evidence link
    if 0.72 <= v <= 0.80 and 0.86 <= u <= 0.94:
        r, g, b = TEAL
    return r, g, b, 255


def rgba(size: int) -> bytes:
    return b"".join(struct.pack("4B", *pixel(x, y, size)) for y in range(size) for x in range(size))


def png(size: int) -> bytes:
    raw = rgba(size)
    rows = b"".join(b"\x00" + raw[y * size * 4:(y + 1) * size * 4] for y in range(size))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9))
            + chunk(b"IEND", b""))


def ico(sizes=(16, 24, 32, 48, 64, 128, 256)) -> bytes:
    """ICO holding embedded PNGs (allowed by MS ICO format, Vista+)."""
    entries, images = [], []
    for s in sizes:
        blob = png(s)
        images.append(blob)
        entries.append(struct.pack("BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(blob), 0))
    header = struct.pack("HHH", 0, 1, len(sizes))
    offset = len(header) + 16 * len(sizes)
    out = bytearray(header)
    for e, blob in zip(entries, images):
        w, h, _r, _g, planes, bits, ln, _off = struct.unpack("BBBBHHII", e)
        out += struct.pack("BBBBHHII", w, h, _r, _g, planes, bits, ln, offset)
        offset += len(blob)
    out += b"".join(images)
    return bytes(out)


files = {
    "32x32.png": png(32),
    "128x128.png": png(128),
    "128x128@2x.png": png(256),
    "icon.png": png(512),
    "icon.ico": ico(),
}
for name, data in files.items():
    (OUT / name).write_bytes(data)
    print(f"wrote src-tauri/icons/{name} ({len(data)} bytes)")

# sanity: re-read the ICO header
d = (OUT / "icon.ico").read_bytes()
res, typ, count = struct.unpack("HHH", d[:6])
print(f"icon.ico: reserved={res} type={typ} images={count} size={len(d)}")
assert res == 0 and typ == 1 and count == 7
