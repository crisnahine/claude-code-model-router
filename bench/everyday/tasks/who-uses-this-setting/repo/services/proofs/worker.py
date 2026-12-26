"""Makes the small pictures that the shop shows instead of the originals."""
from io import BytesIO

from common import limits
from common import settings as config
from common.queue import Queue, work
from common.store import Store

GREY = (236, 236, 236)


def make(store: Store, photo: str, settings) -> list:
    """Write the proof and the thumbnail beside a photo. What is too large to open here gets a grey one."""
    from PIL import Image, ImageOps
    if store.size(photo) > limits.photo_bytes(settings, "proofs.source_max_mb"):
        picture = Image.new("RGB", (1200, 800), GREY)
        store.note(photo, proof="placeholder")
    else:
        picture = ImageOps.exif_transpose(Image.open(BytesIO(store.path(photo).read_bytes()))).convert("RGB")
        store.note(photo, proof="ready", width=picture.width, height=picture.height)
    written = []
    for name, edge in (("proof", settings.get("proofs.edge_px")), ("thumb", settings.get("proofs.thumb_px"))):
        small = picture.resize(limits.fit(picture.width, picture.height, edge), Image.LANCZOS)
        target = store.path(photo).with_suffix(f".{name}.jpg")
        small.save(target, quality=settings.get("proofs.quality"), optimize=True)
        written.append(target)
    return written


def main() -> None:
    settings = config.load()
    store = Store(settings)
    work(Queue(settings, "proofs"), lambda message: make(store, message["photo"], settings))


if __name__ == "__main__":
    main()
