# pixel-art-upscaler

A small CLI that upscales pixel art by an integer factor with
nearest-neighbour sampling, so it stays crisp — the opposite of the
blurry upscale most image tools do.

Use it for game sprites, icons, and pixel-art prints: a 16×16 sprite
at 4x becomes a clean 64×64 image, with every original pixel as a
solid 4×4 block and no blended edges in between.

## Why nearest neighbour?

Most image scalers interpolate: a hard edge between a red pixel and a
black pixel becomes a gradient of muddy in-between colours. That is
fine for photos and fatal for pixel art, where the hard edge *is* the
art. Nearest-neighbour sampling copies each source pixel into a whole
block of output pixels, so the upscaled image contains exactly the
colours of the original — just bigger.

```console
$ pixel-upscale sprite.png -o sprite-4x.png --factor 4
sprite.png (16x16, 412 B) -> sprite-4x.png (64x64, 1,204 B) [4x]
done: 1 file(s) upscaled 4x
```

## Install

```console
pip install .
# or, to try it without installing:
PYTHONPATH=src python3 -m pixel_art_upscaler.cli sprite.png --factor 4
```

Requires Python 3.9+. There are **no dependencies** — PNG reading and
writing are implemented in pure Python stdlib (`zlib`, `struct`), so
the tool works anywhere Python runs. (Pillow is not used, deliberately:
a one-file PNG codec is smaller than the dependency it would replace,
and it keeps installs instant.)

## Usage

```console
# Single file (output defaults to sprite-4x.png next to the input)
pixel-upscale sprite.png --factor 4

# Explicit output
pixel-upscale sprite.png -o sprite-4x.png --factor 4

# A whole folder (writes to sprites_4x/, files named sprite-4x.png)
pixel-upscale sprites/ --factor 4

# Several files into one folder
pixel-upscale a.png b.png -o out/ --factor 2
```

`--factor` is an integer from 1 to 64 (2, 3 and 4 are the usual ones).
Batch mode never overwrites the originals: output names always carry
the factor, e.g. `hero-4x.png`.

## Demo

Open `index.html` in a browser: the same 10×8 sprite upscaled with
nearest neighbour (crisp) next to the default smoothed upscale
(blurry), at 2x / 4x / 8x.

## Supported PNGs

- 8-bit, non-interlaced, colour type **2 (RGB)** or **6 (RGBA)**
- All five PNG row filters on decode (None, Sub, Up, Average, Paeth)

Anything else fails with a clear error naming the format instead of
producing a corrupt file, for example:

```console
$ pixel-upscale palette.png --factor 4
error: palette.png: unsupported PNG colour type 3 (palette); only RGB (2) and RGBA (6) are supported
```

## Limitations

- Palette (colour type 3), greyscale, 16-bit and interlaced (Adam7)
  PNGs are rejected — convert them to RGB/RGBA first (e.g. with any
  image editor or `ffmpeg -i in.png -pix_fmt rgba out.png`).
- Output is always written with filter 0 (None). That is slightly
  larger than an optimally filtered PNG, but it is simple, correct,
  and still far smaller than a blurred upscale of the same image.
- This is an upscaler, not a resampler: it never invents detail, and
  it never smooths. If you want a smooth photographic upscale, use a
  different tool.

## Development

```console
python -m unittest discover -s tests -v
python -m py_compile src/pixel_art_upscaler/*.py
```

Tests generate their test PNGs in code with the project's own
encoder, so they need no external files and no Pillow.

## License

MIT — see [LICENSE](LICENSE).
