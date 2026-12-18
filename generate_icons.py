from pathlib import Path
import struct
import zlib


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _encode_png(pixels: list[list[tuple[int, int, int, int]]]) -> bytes:
    height = len(pixels)
    width = len(pixels[0]) if height else 0
    raw = bytearray()
    for row in pixels:
        raw.append(0)
        for r, g, b, a in row:
            raw.extend((r, g, b, a))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


class _Canvas16:
    def __init__(self, size: int = 16, color: tuple[int, int, int, int] = (90, 90, 90, 255)) -> None:
        self.size = size
        self.color = color
        self.grid = [[(0, 0, 0, 0) for _ in range(size)] for _ in range(size)]

    def px(self, x: int, y: int, rgba: tuple[int, int, int, int] | None = None) -> None:
        if 0 <= x < self.size and 0 <= y < self.size:
            self.grid[y][x] = rgba if rgba is not None else self.color

    def hline(self, x1: int, x2: int, y: int) -> None:
        for x in range(min(x1, x2), max(x1, x2) + 1):
            self.px(x, y)

    def vline(self, x: int, y1: int, y2: int) -> None:
        for y in range(min(y1, y2), max(y1, y2) + 1):
            self.px(x, y)

    def line(self, x0: int, y0: int, x1: int, y1: int) -> None:
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.px(x0, y0)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy


def make_undo_icon() -> bytes:
    c = _Canvas16()
    # Săgeată spre stânga + arc întors în jos-dreapta
    c.line(2, 6, 5, 3)
    c.line(2, 6, 5, 9)
    c.hline(2, 10, 6)
    c.hline(10, 12, 6)
    c.vline(12, 7, 10)
    c.hline(8, 12, 11)
    return _encode_png(c.grid)


def make_restart_icon() -> bytes:
    c = _Canvas16()
    # Cerc deschis în dreapta-sus cu vârf de săgeată
    c.hline(6, 10, 2)
    c.line(4, 3, 3, 5)
    c.vline(3, 5, 10)
    c.line(4, 11, 6, 13)
    c.hline(6, 10, 13)
    c.line(11, 12, 12, 10)
    c.vline(12, 6, 10)
    # Vârful săgeții de refresh
    c.line(12, 3, 10, 5)
    c.line(12, 3, 14, 5)
    return _encode_png(c.grid)


def make_shuffle_icon() -> bytes:
    c = _Canvas16()
    # Două linii încrucișate cu vârfuri în dreapta
    c.line(2, 4, 6, 4)
    c.line(6, 4, 13, 11)
    c.line(13, 11, 10, 11)
    c.line(13, 11, 13, 8)

    c.line(2, 11, 6, 11)
    c.line(6, 11, 13, 4)
    c.line(13, 4, 10, 4)
    c.line(13, 4, 13, 7)
    return _encode_png(c.grid)


def make_hint_icon() -> bytes:
    c = _Canvas16()
    # Contur discret de bec + soclu
    c.hline(6, 9, 2)
    c.px(4, 3)
    c.px(11, 3)
    c.vline(3, 4, 6)
    c.vline(12, 4, 6)
    c.px(4, 7)
    c.px(11, 7)
    c.vline(5, 8, 9)
    c.vline(10, 8, 9)
    c.hline(6, 9, 10)
    c.hline(6, 9, 12)
    c.hline(7, 8, 13)
    return _encode_png(c.grid)


def main() -> None:
    out_dir = Path("mahjong/assets/icons")
    out_dir.mkdir(parents=True, exist_ok=True)

    icons = {
        "undo.png": make_undo_icon(),
        "restart.png": make_restart_icon(),
        "shuffle.png": make_shuffle_icon(),
        "hint.png": make_hint_icon(),
    }

    for name, data in icons.items():
        target = out_dir / name
        target.write_bytes(data)
        print("Generat:", target.resolve())


if __name__ == "__main__":
    main()