"""What we look at before a photo gets into the house."""
import struct

from common import limits
from common.web import Refused

SIGNS = (
    (b"\xff\xd8\xff", "jpeg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"II*\x00", "tiff"),
    (b"MM\x00*", "tiff"),
)
FRAMES = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def kind_of(content: bytes) -> str:
    """The kind of picture, by its first bytes. A name can lie."""
    for sign, kind in SIGNS:
        if content.startswith(sign):
            return kind
    if content[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1"):
        return "heic"
    return ""


def dimensions(content: bytes, kind: str):
    """Width and height in pixels, or None for the kinds that we can't read without opening them."""
    if kind == "png" and len(content) >= 24:
        return struct.unpack(">II", content[16:24])
    if kind == "jpeg":
        at = 2
        while at + 9 < len(content) and content[at] == 0xFF:
            marker, length = content[at + 1], struct.unpack(">H", content[at + 2:at + 4])[0]
            if marker in FRAMES:
                height, width = struct.unpack(">HH", content[at + 5:at + 9])
                return width, height
            at += 2 + length
    return None


def inspect(content: bytes, settings) -> str:
    """The kind of a photo that we take. Everything else is Refused."""
    allowed = limits.photo_bytes(settings)
    if len(content) > allowed:
        raise Refused(413, "too_large", f"This photo has {limits.readable(len(content))}. We take up to "
                                        f"{limits.readable(allowed)}.")
    kind = kind_of(content)
    if kind not in settings.get("uploads.types"):
        raise Refused(415, "unknown_kind", "We can't print this kind of file.")
    size = dimensions(content, kind)
    if size and min(size) < settings.get("uploads.smallest_px"):
        raise Refused(422, "too_small", f"{size[0]} x {size[1]} pixels are too few for a print.")
    return kind
