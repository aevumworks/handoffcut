"""Offline pixel acceptance for trusted, static PNG/JPEG inline image parts."""
from hashlib import sha256
from io import BytesIO

MAX_PIXELS = 4_194_304
MAX_BYTES = 16 * 1024 * 1024
FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg"}
MODES = {"RGB", "RGBA", "LA", "P", "L", "1"}


def pixels(im):
    if im.mode not in MODES or getattr(im, "n_frames", 1) != 1:
        raise ValueError("expected a supported static image")
    if not 0 < im.width * im.height <= MAX_PIXELS:
        raise ValueError("image pixel budget")
    rgba = im.convert("RGBA")
    return im.size, sha256(rgba.tobytes()).hexdigest(), sha256(rgba.getchannel("A").tobytes()).hexdigest()


def review(approved, observed_bytes, declared_mime):
    """Compare decoded sample values, not compressed bytes or color management."""
    from PIL import Image
    expected_size, expected_rgba, expected_alpha = pixels(approved)
    if type(observed_bytes) is not bytes or not 0 < len(observed_bytes) <= MAX_BYTES:
        raise ValueError("bounded inline bytes required")
    with Image.open(BytesIO(observed_bytes), formats=list(FORMATS)) as observed:
        mime = FORMATS[observed.format]
        size, rgba, alpha = pixels(observed)
    changes = []
    if mime != declared_mime:
        changes.append("mime_type")
    if size != expected_size:
        changes.append("dimensions")
    if rgba != expected_rgba:
        changes.append("rgba_samples")
    if alpha != expected_alpha:
        changes.append("alpha_samples")
    return {"matched": not changes, "differences": changes,
            "observed_format": mime, "observed_dimensions": list(size)}


def png_bytes(approved):
    """Explicit lossless representation of supported sample values."""
    pixels(approved)
    out = BytesIO()
    approved.convert("RGBA").save(out, format="PNG")
    data = out.getvalue()
    if len(data) > MAX_BYTES:
        raise ValueError("encoded image byte budget")
    return data


def main(argv=None):
    import argparse
    import json
    from pathlib import Path
    from PIL import Image

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("observed", type=Path)
    p.add_argument("--declared-mime", required=True, choices=tuple(FORMATS.values()))
    a = p.parse_args(argv)
    try:
        with a.approved.open("rb") as f:
            source = f.read(MAX_BYTES+1)
        if len(source) > MAX_BYTES:
            raise ValueError("approved image byte budget")
        with a.observed.open("rb") as f:
            observed = f.read(MAX_BYTES+1)
        with Image.open(BytesIO(source), formats=list(FORMATS)) as im:
            report = review(im, observed, a.declared_mime)
    except (OSError, ValueError, Image.DecompressionBombError):
        p.exit(2, "image pixel receipt unavailable\n")
    print(json.dumps(report, sort_keys=True))
    return int(not report["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
