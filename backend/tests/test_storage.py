import io

from PIL import Image

from app import storage


def _sample_jpeg_bytes(size=(3000, 1500)) -> io.BytesIO:
    img = Image.new("RGB", size, color=(200, 50, 50))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf


def test_save_image_resizes_and_creates_thumbnail():
    buf = _sample_jpeg_bytes()

    image_path, thumbnail_path, media_ref = storage.save_image(buf, subfolder="documents")

    assert image_path.exists()
    assert thumbnail_path.exists()

    with Image.open(image_path) as img:
        assert max(img.size) <= storage.MAX_DIMENSION
    with Image.open(thumbnail_path) as thumb:
        assert max(thumb.size) <= storage.THUMBNAIL_DIMENSION

    assert media_ref.startswith("media-source://media_source/local/documenthandling/images/documents/")
    assert media_ref.endswith(".jpg")


def test_save_image_without_subfolder():
    buf = _sample_jpeg_bytes((800, 800))
    image_path, _thumb, media_ref = storage.save_image(buf)
    assert image_path.exists()
    assert "/images/" in media_ref
