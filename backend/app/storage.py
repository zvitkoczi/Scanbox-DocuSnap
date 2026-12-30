"""Image storage: saves the original (resized, EXIF-corrected) into the shared
Home Assistant media folder, and a small thumbnail into our private data dir.
"""
import uuid
from pathlib import Path
from typing import BinaryIO, Tuple

from PIL import Image, ImageOps

from .config import get_settings

MAX_DIMENSION = 2000
THUMBNAIL_DIMENSION = 400


def _save_resized(img: Image.Image, dest: Path, max_dim: int) -> None:
    img = ImageOps.exif_transpose(img)  # fix camera-rotated photos
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    img.thumbnail((max_dim, max_dim))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, format="JPEG", quality=88)


def save_image(file_obj: BinaryIO, subfolder: str = "") -> Tuple[Path, Path, str]:
    """Save an uploaded image as a resized original + thumbnail.

    Returns (image_path, thumbnail_path, media_source_ref) where
    media_source_ref is the media-source:// URI usable as an ai_task
    attachment once the add-on's /media mapping is in place.
    """
    settings = get_settings()
    image_id = str(uuid.uuid4())
    filename = f"{image_id}.jpg"

    rel_dir = Path(subfolder) if subfolder else Path(".")
    image_path = settings.images_dir / rel_dir / filename
    thumbnail_path = settings.thumbnails_dir / rel_dir / filename

    with Image.open(file_obj) as img:
        _save_resized(img, image_path, MAX_DIMENSION)
    with Image.open(image_path) as img:
        _save_resized(img, thumbnail_path, THUMBNAIL_DIMENSION)

    media_rel = (rel_dir / filename).as_posix().lstrip("./")
    media_source_ref = f"{settings.media_source_prefix}/images/{media_rel}"
    return image_path, thumbnail_path, media_source_ref


def delete_files(*paths: str) -> None:
    """Best-effort delete of one or more stored files (image/thumbnail). A
    missing file is not an error - the DB row is the source of truth for
    whether a document exists, not the file on disk."""
    for raw_path in paths:
        Path(raw_path).unlink(missing_ok=True)
