from dataclasses import dataclass

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "application/pdf": ".pdf",
}


# The first bytes of a real file of each type
SIGNATURES = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
    "application/pdf": b"%PDF-",
}


def matches_type(content_type: str, data: bytes) -> bool:
    return data.startswith(SIGNATURES[content_type])


@dataclass
class UploadedFile:
    """An upload that has already passed the checks in the api layer."""

    original_name: str
    content_type: str
    extension: str
    data: bytes
