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

## Verify image order at the serialized request boundary

The ordered inline-image roster accepts the narrow captured shape of
one user message containing only explicit inline PNG/JPEG parts.
It compares each decoded image against the independently approved
ordered image list. Remote image references are not fetched, and
unsupported capture shapes are unavailable rather than accepted.

Ten actual SDK requests in total, OpenAI 3.76.1 Responses and Google
GenAI 3.12.0 generate_content (five per provider), were captured by
in-process HTTPX2 MockTransport and given fictional error responses.
There was no live network/model request. The capture uses the observed
vendor-specific representation (OpenAI data URL; Gemini inlineData
with mime_type and URL-safe base64). The exact ordered pair passes for
both; swapped, missing, duplicated and flattened-alpha variants fail.
The extra local controls also cover malformed/remote references and
wrong MIME. This is only an image roster contract, not validation of
model, text prompt, tools, authorization or server-side image handling.

```sh
python -m pip install google-genai==3.12.0 openai==3.76.1 httpx2==2.18.4 Pillow==13.0.0
python -B -m unittest test_image_part_pixels test_image_wire_roster -v
```

## A separate visual orientation contract for EXIF-tagged inputs

Exact raw samples do not establish intended orientation. A separate native
matrix used asymmetric 7x5 invented PNG/JPEG images and each of the eight
ordinary EXIF orientations, with actual Gemini SDK versions 3.11.0 and
3.12.0. Each version makes 48 local Part constructions across implicit,
explicit raw-sample PNG, and explicit normalized PNG. The implicit path
loses the tag on the observed images (JPEG also re-encodes). The raw PNG
path preserves exact unrotated pixels but not orientation: 14 of 16
cases fail the intended *display* contract per version. The normalized
PNG control passes every case (32 total), including mirrored and
dimension-swapping orientation values. No network/service call.

```python
from image_display_orientation import normalized_png, display_review
part = types.Part.from_bytes(data=normalized_png(im), mime_type="image/png")
assert display_review(im, part.inline_data.data,
                      part.inline_data.mime_type)["normalized_matches"]
```

This explicitly chooses physical normalization before transport, not
retaining EXIF metadata or assuming the model honors it. Independent
integer-coordinate tests check each source pixel's expected destination,
rather than relying on an orientation tag or another invocation of the
same helper as oracle. Color profiles, animation, and model perception
are out of scope. Inputs are trusted static bounded PNG/JPEG images.

## Verify mixed text/image occurrences together

Checking just the image list misses caption swaps, missing instructions
and text relocation, even if every image is correct. The narrow
`review_mixed` receipt binds one approved ordered list of literal text and
physically normalized image occurrences to the actual serialized Gemini
request capture. It reports only differing ordinals and field categories,
not the content. Unknown part types, file references, and multiple messages
are unavailable; no remote image is fetched.

Six actual SDK 3.12.0 serializations were captured with an in-process
HTTPX2 MockTransport returning a fictional HTTP 400. One exact five-part
request passes. Deliberately wrong labels with identical images, missing
label, swapped images, raw unnormalized first image, and moved prompt
are separately rejected. These are caller-produced negative controls,
not claims that the SDK spontaneously makes those mistakes. There was
no live/model call, and the receipt says nothing about model understanding.

```python
from mixed_image_wire_receipt import review_mixed

approved = [("text", "Image A"), ("image", original_a),
            ("text", "Image B"), ("image", original_b)]
report = review_mixed(approved, captured_request_json)
```

Reproduce with `python -B mixed_image_wire_native.py` after installing
the same pinned dependencies as above. A compared result needs
`matched == True` to be accepted.
