"""Command-line interface for pixel-art-upscaler.

Usage:
    pixel-upscale sprite.png -o sprite-4x.png --factor 4
    pixel-upscale sprites/ --factor 3          # batch: sprites_3x/
    pixel-upscale a.png b.png -o out/ --factor 2
"""

import argparse
import os
import sys

from .png import UnsupportedPNGError, read_png, upscale, write_png


def _default_output(input_path, factor):
    base, _ = os.path.splitext(input_path)
    return f"{base}-{factor}x.png"


def upscale_file(input_path, output_path, factor):
    """Upscale one PNG. Returns a summary dict."""
    image = read_png(input_path)
    upscaled = upscale(image, factor)
    in_size = os.path.getsize(input_path)
    write_png(output_path, upscaled)
    out_size = os.path.getsize(output_path)
    return {
        "input": input_path,
        "output": output_path,
        "in_size": (image.width, image.height),
        "out_size": (upscaled.width, upscaled.height),
        "in_bytes": in_size,
        "out_bytes": out_size,
        "factor": factor,
    }


def _print_summary(s):
    iw, ih = s["in_size"]
    ow, oh = s["out_size"]
    print(
        f"{s['input']} ({iw}x{ih}, {s['in_bytes']} B)"
        f" -> {s['output']} ({ow}x{oh}, {s['out_bytes']} B)"
        f" [{s['factor']}x]"
    )


def _collect_inputs(inputs):
    files = []
    for path in inputs:
        if os.path.isdir(path):
            for name in sorted(os.listdir(path)):
                if name.lower().endswith(".png"):
                    files.append(os.path.join(path, name))
        elif os.path.isfile(path):
            files.append(path)
        else:
            raise FileNotFoundError(f"no such file or directory: {path}")
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="pixel-upscale",
        description=(
            "Upscale pixel art by an integer factor with nearest-neighbour "
            "sampling, so it stays crisp instead of blurry."
        ),
    )
    parser.add_argument("input", nargs="+", help="PNG file(s) or folder(s) of PNGs")
    parser.add_argument("-o", "--output", help="output file (single input) or folder (batch)")
    parser.add_argument(
        "--factor", type=int, default=4,
        help="integer upscale factor, e.g. 2, 3, 4 (default: 4)",
    )
    args = parser.parse_args(argv)

    if args.factor < 1 or args.factor > 64:
        print("error: --factor must be between 1 and 64", file=sys.stderr)
        return 2

    try:
        files = _collect_inputs(args.input)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not files:
        print("error: no PNG files found", file=sys.stderr)
        return 2

    batch = len(files) > 1 or os.path.isdir(args.input[0])
    if args.output and not batch and len(files) == 1:
        outputs = [args.output]
    elif args.output:
        outdir = args.output
        os.makedirs(outdir, exist_ok=True)
        # Keep the factor in batch output names so the original is never overwritten.
        outputs = [
            os.path.join(
                outdir,
                f"{os.path.splitext(os.path.basename(f))[0]}-{args.factor}x.png",
            )
            for f in files
        ]
    elif batch:
        # One output folder per input folder, e.g. sprites/ -> sprites_4x/
        first_dir = args.input[0] if os.path.isdir(args.input[0]) else os.path.dirname(files[0])
        outdir = f"{first_dir.rstrip(os.sep)}_{args.factor}x" if first_dir else f"._{args.factor}x"
        os.makedirs(outdir, exist_ok=True)
        outputs = [
            os.path.join(
                outdir,
                f"{os.path.splitext(os.path.basename(f))[0]}-{args.factor}x.png",
            )
            for f in files
        ]
    else:
        outputs = [_default_output(files[0], args.factor)]

    failures = 0
    for src, dst in zip(files, outputs):
        try:
            _print_summary(upscale_file(src, dst, args.factor))
        except UnsupportedPNGError as e:
            print(f"error: {src}: {e}", file=sys.stderr)
            failures += 1
        except (OSError, ValueError) as e:
            print(f"error: {src}: {e}", file=sys.stderr)
            failures += 1
    if failures:
        print(f"done with {failures} error(s)", file=sys.stderr)
        return 1
    print(f"done: {len(files)} file(s) upscaled {args.factor}x")
    return 0


if __name__ == "__main__":
    sys.exit(main())
