# Inline image handoff: decoded pixels are part of the contract

[Google GenAI SDK issue #3632](https://github.com/googleapis/python-genai/issues/3632)
reports that in-memory RGBA, LA and palette images lack a JPEG-compatible
mode. A contributor has already submitted [PR #3633](https://github.com/googleapis/python-genai/pull/3633).
This repository does not duplicate that fix. It checks the actual part
bytes independently, including successful but lossy JPEG fallback.

Python 3.12, Google GenAI 3.12.0 and Pillow 13.0.0, synthetic 4x4 inputs:

| Approved in-memory mode | Actual SDK Part(image) | Exact decoded RGBA samples | Explicit PNG part |
| --- | --- | --- | --- |
| RGB | JPEG | Different | Match |
| RGBA | encoding error | unavailable | Match |
| LA | encoding error | unavailable | Match |
| P (palette transparency) | encoding error | unavailable | Match |
| L | JPEG | Different | Match |
| 1 | JPEG | Different | Match |

A cropped RGBA PNG also failed the implicit conversion but the explicitly
encoded PNG preserved all decoded pixel samples. No service request is
sent; these are actual SDK constructors and a local independent decoder.

```sh
python -m pip install google-genai==3.12.0 Pillow==13.0.0
python -B -m unittest test_image_part_pixels -v
python -B image_part_pixels.py approved.png captured.png --declared-mime image/png
```

For in-memory image delivery, use `types.Part.from_bytes(data=png_bytes(im),
mime_type="image/png")` and pass its inline data to `review` before sending.
The receipt checks static supported PNG/JPEG decoded RGBA and alpha samples,
dimensions and declared MIME. It intentionally does not claim preservation
of metadata, color-managed appearance, animations, upload success, or
model perception. Use only trusted local images and captured part bytes.
