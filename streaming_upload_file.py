"""Explicit file ownership for a streaming multipart SDK upload."""
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def opened_upload(path,filename,media_type="application/octet-stream"):
    if not isinstance(filename,str) or not filename or any(c in filename for c in "\r\n\0/\\"):
        raise ValueError("explicit single filename required")
    if not isinstance(media_type,str) or not media_type or any(c in media_type for c in "\r\n\0"):
        raise ValueError("explicit media type required")
    # The calling API must finish consuming the stream within the context.
    # This helper performs no upload and owns only the opened handle.
    with Path(path).open("rb") as handle:
        yield filename,handle,media_type
