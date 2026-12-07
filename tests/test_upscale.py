"""Tests for pixel-art-upscaler.

Test PNGs are generated in code with the project's own encoder, so the
tests need no external files and no Pillow. They also exercise the decoder
against a PNG written with a non-trivial filter (Sub), built by hand.
"""

import struct
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pixel_art_upscaler.png import (  # noqa: E402
    PngImage,
    UnsupportedPNGError,
    decode_png_bytes,
    encode_png_bytes,
    upscale,
)


def _make_image(width, height, colour_type, pixels):
    """pixels: list of rows, each a list of (R, G, B[, A]) tuples."""
    channels = 3 if colour_type == 2 else 4
    data = bytearray()
    for row in pixels:
        for px in row:
            data += bytes(px[:channels])
    return PngImage(width, height, colour_type, bytes(data))


# A 4x3 RGB sprite with distinct colours per pixel — any blending in the
# upscale would show up immediately as a wrong pixel.
SPRITE_RGB = [
    [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)],
    [(0, 0, 0), (255, 255, 255), (255, 0, 255), (0, 255, 255)],
    [(128, 64, 32), (10, 20, 30), (200, 100, 50), (1, 2, 3)],
]


class TestUpscale(unittest.TestCase):
    def test_dimensions_and_crisp_pixels_rgb(self):
        img = _make_image(4, 3, 2, SPRITE_RGB)
        out = upscale(img, 4)
        self.assertEqual((out.width, out.height), (16, 12))
        self.assertEqual(out.colour_type, 2)
        for y in range(3):
            for x in range(4):
                expected = SPRITE_RGB[y][x]
                for dy in range(4):
                    for dx in range(4):
                        self.assertEqual(
                            out.pixel(x * 4 + dx, y * 4 + dy), expected,
                            f"pixel ({x},{y}) block not a clean copy",
                        )

    def test_factor_2_rgba_with_transparency(self):
        pixels = [
            [(255, 0, 0, 255), (0, 0, 0, 0)],
            [(0, 255, 0, 128), (0, 0, 255, 255)],
        ]
        img = _make_image(2, 2, 6, pixels)
        out = upscale(img, 2)
        self.assertEqual((out.width, out.height), (4, 4))
        self.assertEqual(out.pixel(0, 0), (255, 0, 0, 255))
        self.assertEqual(out.pixel(2, 0), (0, 0, 0, 0))  # alpha preserved
        self.assertEqual(out.pixel(0, 2), (0, 255, 0, 128))

    def test_factor_1_is_identity(self):
        img = _make_image(4, 3, 2, SPRITE_RGB)
        out = upscale(img, 1)
        self.assertEqual(out.data, img.data)
        self.assertEqual((out.width, out.height), (4, 3))

    def test_bad_factor_rejected(self):
        img = _make_image(4, 3, 2, SPRITE_RGB)
        for bad in (0, -1, 65):
            with self.assertRaises(ValueError):
                upscale(img, bad)


class TestPngRoundTrip(unittest.TestCase):
    def test_encode_decode_round_trip(self):
        img = _make_image(4, 3, 2, SPRITE_RGB)
        back = decode_png_bytes(encode_png_bytes(img))
        self.assertEqual((back.width, back.height), (4, 3))
        self.assertEqual(back.colour_type, 2)
        self.assertEqual(back.data, img.data)

    def test_decode_sub_filter(self):
        # Hand-build a 2x1 RGB PNG using filter 1 (Sub) to prove the
        # decoder handles filters other than None.
        raw = bytes([1, 10, 20, 30, 5, 5, 5])  # filter 1, then deltas
        # Row pixels: (10,20,30), (15,25,35)
        ihdr = struct.pack(">IIBBBBB", 2, 1, 8, 2, 0, 0, 0)

        def chunk(ctype, data):
            return (
                struct.pack(">I", len(data)) + ctype + data
                + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
            )

        png = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw))
            + chunk(b"IEND", b"")
        )
        img = decode_png_bytes(png)
        self.assertEqual(img.pixel(0, 0), (10, 20, 30))
        self.assertEqual(img.pixel(1, 0), (15, 25, 35))

    def test_palette_png_rejected_with_clear_error(self):
        img = _make_image(2, 1, 2, [[(1, 2, 3), (4, 5, 6)]])
        png = bytearray(encode_png_bytes(img))
        # IHDR colour type lives at offset 8 + 8 (len+type) + 9 (w,h,bit depth).
        png[8 + 8 + 9] = 3
        # Fix the IHDR CRC so the file is rejected for the colour type,
        # not for a bad CRC.
        ihdr_data = bytes(png[8 + 8:8 + 8 + 13])
        crc = zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF
        png[8 + 8 + 13:8 + 8 + 17] = struct.pack(">I", crc)
        with self.assertRaises(UnsupportedPNGError) as cm:
            decode_png_bytes(bytes(png))
        self.assertIn("3", str(cm.exception))
        self.assertIn("palette", str(cm.exception).lower())

    def test_not_a_png_rejected(self):
        with self.assertRaises(ValueError):
            decode_png_bytes(b"definitely not a png")


if __name__ == "__main__":
    unittest.main()
