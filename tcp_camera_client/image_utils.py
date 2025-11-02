from __future__ import annotations

import io
from typing import Optional

from PyQt5.QtGui import QImage, QPixmap


def pixmap_from_bytes(image_bytes: bytes) -> Optional[QPixmap]:
    """Decode image bytes into a QPixmap, falling back to Pillow when needed."""

    pixmap = QPixmap()
    if pixmap.loadFromData(image_bytes):
        return pixmap

    try:
        from PIL import Image
    except ImportError:  # pragma: no cover - Pillow is an optional dependency at runtime
        return None

    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    except Exception:  # noqa: BLE001
        return None

    data = image.tobytes("raw", "RGBA")
    qimage = QImage(data, image.width, image.height, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qimage)
