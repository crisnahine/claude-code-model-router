"""Sizes of photos, in bytes and in pixels."""

MB = 1024 * 1024
MM_PER_INCH = 25.4


def photo_bytes(settings, key: str = "uploads.max_mb") -> int:
    """How many bytes a photo may have, by a setting in MB."""
    return int(settings.get(key) * MB)


def pixels(mm: float, dpi: int) -> int:
    """How many pixels a length on paper takes."""
    return round(mm / MM_PER_INCH * dpi)


def fit(width: int, height: int, edge: int) -> tuple:
    """The largest size of the same shape whose longer side has at most so many pixels. Never larger than the picture."""
    longer = max(width, height)
    if longer <= edge:
        return width, height
    return max(1, round(width * edge / longer)), max(1, round(height * edge / longer))


def readable(size: int) -> str:
    """1572864 -> "1.5 MB"."""
    if size < 1024:
        return f"{size} bytes"
    for unit in ("kB", "MB", "GB", "TB"):
        size /= 1024
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
