"""Minimal PNG decode/encode in pure Python stdlib.

Supports 8-bit, non-interlaced PNGs with colour type 2 (RGB) or 6 (RGBA)
— the two types almost every pixel-art export produces. All five PNG
row filters (None, Sub, Up, Average, Paeth) are decoded, so files written
by other tools round-trip correctly. Encoding always uses filter 0
(None), which is simple and correct; compression is left to zlib.

Anything else (palette, greyscale, 16-bit, interlaced) raises
UnsupportedPNGError naming the exact type, instead of silently
producing a corrupt file.
"""

import struct
import zlib

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# colour type -> (name, channels)
_COLOUR_TYPES = {
    0: ("greyscale", 1),
    2: ("RGB", 3),
    3: ("palette", 1),
    4: ("greyscale+alpha", 2),
    6: ("RGBA", 4),
}

_SUPPORTED = (2, 6)


class UnsupportedPNGError(ValueError):
    """Raised when a PNG uses a format this module does not support."""


class PngImage:
    """An in-memory 8-bit RGB/RGBA image. ``data`` is row-major pixel bytes."""

    def __init__(self, width, height, colour_type, data):
        self.width = width
        self.height = height
        self.colour_type = colour_type
        self.channels = _COLOUR_TYPES[colour_type][1]
        self.data = bytes(data)

    def pixel(self, x, y):
        """Return the (R, G, B[, A]) tuple at (x, y)."""
        off = (y * self.width + x) * self.channels
        return tuple(self.data[off:off + self.channels])

    def __repr__(self):  # pragma: no cover - debugging aid
        name = _COLOUR_TYPES[self.colour_type][0]
        return f"PngImage({self.width}x{self.height}, {name})"


def _chunk(chunk_type, data):
    return (
        struct.pack(">I", len(data))
        + chunk_type
        + data
        + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
    )


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter(raw, width, height, channels):
    """Undo PNG row filtering. ``raw`` is the zlib-decompressed IDAT data."""
    stride = width * channels
    out = bytearray()
    prev = bytearray(stride)
    pos = 0
    for _ in range(height):
        if pos >= len(raw):
            raise ValueError("truncated PNG image data")
        ftype = raw[pos]
        pos += 1
        row = bytearray(raw[pos:pos + stride])
        pos += stride
        if len(row) != stride:
            raise ValueError("truncated PNG image data")
        if ftype == 0:
            pass
        elif ftype == 1:  # Sub
            for i in range(channels, stride):
                row[i] = (row[i] + row[i - channels]) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                a = row[i - channels] if i >= channels else 0
                row[i] = (row[i] + ((a + prev[i]) // 2)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                a = row[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                row[i] = (row[i] + _paeth(a, b, c)) & 0xFF
        else:
            raise ValueError(f"unknown PNG filter type {ftype}")
        out += row
        prev = row
    return bytes(out)


def decode_png_bytes(data):
    """Decode PNG bytes into a PngImage. Raises UnsupportedPNGError/ValueError."""
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("not a PNG file (bad signature)")
    pos = 8
    ihdr = None
    idat = bytearray()
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError("truncated PNG chunk header")
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        if len(chunk) != length:
            raise ValueError("truncated PNG chunk")
        pos += 8 + length + 4
        if ctype == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
    if ihdr is None:
        raise ValueError("PNG has no IHDR chunk")
    width, height, bit_depth, colour_type, compression, filter_method, interlace = ihdr
    if bit_depth != 8:
        raise UnsupportedPNGError(
            f"unsupported PNG bit depth {bit_depth} (only 8-bit is supported)"
        )
    if colour_type not in _SUPPORTED:
        name, _ = _COLOUR_TYPES.get(colour_type, ("unknown", 0))
        raise UnsupportedPNGError(
            f"unsupported PNG colour type {colour_type} ({name}); "
            "only RGB (2) and RGBA (6) are supported"
        )
    if compression != 0 or filter_method != 0:
        raise UnsupportedPNGError(
            f"unsupported PNG compression/filter method "
            f"({compression}/{filter_method}); only 0/0 are supported"
        )
    if interlace != 0:
        raise UnsupportedPNGError(
            "unsupported PNG interlace method 1 (Adam7); only non-interlaced PNGs are supported"
        )
    channels = _COLOUR_TYPES[colour_type][1]
    raw = zlib.decompress(bytes(idat))
    pixels = _unfilter(raw, width, height, channels)
    return PngImage(width, height, colour_type, pixels)


def encode_png_bytes(image):
    """Encode a PngImage to PNG bytes (filter 0, zlib level 9)."""
    ihdr = struct.pack(
        ">IIBBBBB",
        image.width, image.height, 8, image.colour_type, 0, 0, 0,
    )
    stride = image.width * image.channels
    raw = bytearray()
    for y in range(image.height):
        raw.append(0)  # filter: None
        raw += image.data[y * stride:(y + 1) * stride]
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )


def read_png(path):
    with open(path, "rb") as f:
        return decode_png_bytes(f.read())


def write_png(path, image):
    with open(path, "wb") as f:
        f.write(encode_png_bytes(image))


def upscale(image, factor):
    """Return a new PngImage scaled by integer ``factor`` (nearest neighbour).

    Every output pixel is an exact copy of one source pixel — no blending,
    so edges stay crisp.
    """
    if not isinstance(factor, int) or factor < 1 or factor > 64:
        raise ValueError("factor must be an integer between 1 and 64")
    if factor == 1:
        return PngImage(image.width, image.height, image.colour_type, image.data)
    ch = image.channels
    out_w, out_h = image.width * factor, image.height * factor
    out = bytearray(out_w * out_h * ch)
    for y in range(image.height):
        src_row = image.data[y * image.width * ch:(y + 1) * image.width * ch]
        # Repeat each pixel horizontally, then repeat the whole row vertically.
        wide = bytearray()
        for x in range(image.width):
            wide += src_row[x * ch:(x + 1) * ch] * factor
        for k in range(factor):
            start = ((y * factor) + k) * out_w * ch
            out[start:start + len(wide)] = wide
    return PngImage(out_w, out_h, image.colour_type, bytes(out))
