from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage


def qimage_to_rgba_array(image: QImage) -> np.ndarray:
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width = rgba.width()
    height = rgba.height()
    stride = rgba.bytesPerLine()

    ptr = rgba.constBits()
    buffer = np.frombuffer(ptr, dtype=np.uint8, count=stride * height)
    array = buffer.reshape((height, stride))[:, : width * 4]
    return array.reshape((height, width, 4)).copy()


def rgba_array_to_qimage(array: np.ndarray) -> QImage:
    h, w, c = array.shape
    if c != 4:
        msg = "RGBA array must have 4 channels"
        raise ValueError(msg)

    contiguous = np.ascontiguousarray(array, dtype=np.uint8)
    image = QImage(
        contiguous.data,
        w,
        h,
        w * 4,
        QImage.Format.Format_RGBA8888,
    )
    return image.copy()


def scale_to_fit(image: QImage, max_width: int, max_height: int) -> QImage:
    return image.scaled(
        max(1, max_width),
        max(1, max_height),
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
