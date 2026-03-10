from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QImageReader, QMouseEvent, QPaintEvent, QPainter, QPen, QResizeEvent
from PySide6.QtWidgets import QWidget

from .history import MeshHistory
from .image_ops import qimage_to_rgba_array, rgba_array_to_qimage, scale_to_fit
from .mesh import Mesh
from .types import Tool
from .warp_engine import apply_tool_step, drag_mesh_point, warp_image

# Mesh configuration
DEFAULT_GRID_ROWS = 40
DEFAULT_GRID_COLS = 40
HISTORY_CAPACITY = 120

# Brush defaults
DEFAULT_BRUSH_SIZE = 70
DEFAULT_BRUSH_STRENGTH = 0.55

# UI constants
CANVAS_MIN_WIDTH = 520
CANVAS_MIN_HEIGHT = 420
CANVAS_PADDING = 16
GRID_POINT_SNAP_DISTANCE = 14.0


class CanvasWidget(QWidget):
    history_state_changed = Signal(bool, bool)
    image_state_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(CANVAS_MIN_WIDTH, CANVAS_MIN_HEIGHT)

        self.tool = Tool.PULL
        self.brush_size = DEFAULT_BRUSH_SIZE
        self.brush_strength = DEFAULT_BRUSH_STRENGTH
        self.show_grid = False
        self.grid_edit_mode = False
        self.twirl_ccw = True

        self.mesh = Mesh(rows=DEFAULT_GRID_ROWS, cols=DEFAULT_GRID_COLS)
        self.history = MeshHistory(capacity=HISTORY_CAPACITY)

        self.original_qimage: QImage | None = None
        self.original_rgba: np.ndarray | None = None
        self.display_rgba: np.ndarray | None = None
        self.display_size = (0, 0)

        self.rendered_qimage: QImage | None = None
        self.image_origin = QPoint(0, 0)

        self.dragging = False
        self.stroke_changed = False
        self.last_img_pos: tuple[float, float] | None = None
        self.hover_img_pos: tuple[float, float] | None = None
        self.active_grid_point: tuple[int, int] | None = None

    @property
    def has_image(self) -> bool:
        return self.original_qimage is not None and self.display_rgba is not None

    def set_tool(self, tool: Tool) -> None:
        self.tool = tool

    def set_brush_size(self, value: int) -> None:
        self.brush_size = max(4, int(value))
        self.update()

    def set_brush_strength(self, value: int) -> None:
        self.brush_strength = np.clip(value / 100.0, 0.0, 1.0)

    def set_show_grid(self, enabled: bool) -> None:
        self.show_grid = bool(enabled)
        self.update()

    def set_grid_edit_mode(self, enabled: bool) -> None:
        self.grid_edit_mode = bool(enabled)
        self.update()

    def set_twirl_ccw(self, enabled: bool) -> None:
        self.twirl_ccw = bool(enabled)

    def clear_frozen_points(self) -> None:
        if not self.has_image:
            return
        self.mesh.clear_locks()
        self.history.commit(self.mesh)
        self._emit_history_state()
        self._rerender_display()

    def load_image(self, path: str) -> bool:
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            return False

        self.original_qimage = image
        self.original_rgba = qimage_to_rgba_array(image)

        self.mesh = Mesh(rows=DEFAULT_GRID_ROWS, cols=DEFAULT_GRID_COLS)
        self.history = MeshHistory(capacity=HISTORY_CAPACITY)
        self.history.reset(self.mesh)
        self._emit_history_state()

        self._update_display_source()
        self._rerender_display()
        self.image_state_changed.emit(True)
        return True

    def undo(self) -> None:
        if not self.has_image:
            return
        if self.history.undo(self.mesh):
            self._emit_history_state()
            self._rerender_display()

    def redo(self) -> None:
        if not self.has_image:
            return
        if self.history.redo(self.mesh):
            self._emit_history_state()
            self._rerender_display()

    def reset_mesh(self) -> None:
        if not self.has_image:
            return
        self.mesh.reset()
        self.history.reset(self.mesh)
        self._emit_history_state()
        self._rerender_display()

    def export_image(self, out_path: str, use_original_resolution: bool) -> bool:
        if not self.has_image or self.original_rgba is None or self.display_rgba is None:
            return False

        if use_original_resolution:
            src = self.original_rgba
            out_h, out_w = src.shape[0], src.shape[1]
        else:
            src = self.display_rgba
            out_h, out_w = src.shape[0], src.shape[1]

        warped = warp_image(src, self.mesh, out_w, out_h)
        qimg = rgba_array_to_qimage(warped)

        suffix = Path(out_path).suffix.lower()
        if suffix in {".jpg", ".jpeg"}:
            qimg = qimg.convertToFormat(QImage.Format.Format_RGB888)
            return qimg.save(out_path, "JPG", quality=95)
        return qimg.save(out_path, "PNG")

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self.has_image:
            self._update_display_source()
            self._rerender_display()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self.has_image:
            return

        img_pos = self._widget_to_image(event.position().x(), event.position().y())
        if img_pos is None:
            return

        self.dragging = True
        self.stroke_changed = False
        self.last_img_pos = img_pos

        if self.grid_edit_mode:
            w, h = self.display_size
            self.active_grid_point = self.mesh.nearest_point_index(
                img_pos[0],
                img_pos[1],
                w,
                h,
                max_distance=GRID_POINT_SNAP_DISTANCE,
            )
        else:
            changed = self._apply_tool_at(img_pos, (0.0, 0.0))
            self.stroke_changed = self.stroke_changed or changed
            if changed:
                self._rerender_display()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self.has_image:
            return

        img_pos = self._widget_to_image(event.position().x(), event.position().y())
        self.hover_img_pos = img_pos

        if self.dragging and img_pos is not None and self.last_img_pos is not None:
            dx = img_pos[0] - self.last_img_pos[0]
            dy = img_pos[1] - self.last_img_pos[1]

            changed = False
            if self.grid_edit_mode and self.active_grid_point is not None:
                w, h = self.display_size
                row, col = self.active_grid_point
                changed = drag_mesh_point(self.mesh, row, col, (dx, dy), w, h)
            elif not self.grid_edit_mode:
                changed = self._apply_tool_at(img_pos, (dx, dy))

            self.stroke_changed = self.stroke_changed or changed
            self.last_img_pos = img_pos

            if changed:
                self._rerender_display()

        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return

        if self.dragging and self.stroke_changed:
            self.history.commit(self.mesh)
            self._emit_history_state()

        self.dragging = False
        self.stroke_changed = False
        self.active_grid_point = None
        self.last_img_pos = None

    def leaveEvent(self, event: object) -> None:
        super().leaveEvent(event)
        self.hover_img_pos = None
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        painter.fillRect(self.rect(), QColor("#f3f8ff"))

        if self.rendered_qimage is None:
            painter.setPen(QColor("#445"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Open an image to start gooing")
            return

        self._refresh_image_origin()
        painter.drawImage(self.image_origin, self.rendered_qimage)

        if self.show_grid:
            self._draw_grid_overlay(painter)

        if (
            self.hover_img_pos is not None
            and not self.grid_edit_mode
            and self._point_inside_image(self.hover_img_pos)
        ):
            self._draw_brush_preview(painter, self.hover_img_pos)

    def _draw_grid_overlay(self, painter: QPainter) -> None:
        w, h = self.display_size
        pts = self.mesh.pixel_points(w, h)
        ox = self.image_origin.x()
        oy = self.image_origin.y()

        line_pen = QPen(QColor(255, 255, 255, 170), 1.2)
        painter.setPen(line_pen)

        for r in range(self.mesh.rows):
            for c in range(self.mesh.cols - 1):
                p0 = pts[r, c]
                p1 = pts[r, c + 1]
                painter.drawLine(
                    int(ox + p0[0]),
                    int(oy + p0[1]),
                    int(ox + p1[0]),
                    int(oy + p1[1]),
                )

        for c in range(self.mesh.cols):
            for r in range(self.mesh.rows - 1):
                p0 = pts[r, c]
                p1 = pts[r + 1, c]
                painter.drawLine(
                    int(ox + p0[0]),
                    int(oy + p0[1]),
                    int(ox + p1[0]),
                    int(oy + p1[1]),
                )

        for r in range(self.mesh.rows):
            for c in range(self.mesh.cols):
                p = pts[r, c]
                locked = self.mesh.locked_mask[r, c]
                color = QColor("#ff4f9a") if locked else QColor("#40e0d0")
                painter.setBrush(color)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QRectF(ox + p[0] - 2.2, oy + p[1] - 2.2, 4.4, 4.4))

    def _draw_brush_preview(self, painter: QPainter, img_pos: tuple[float, float]) -> None:
        ox = self.image_origin.x()
        oy = self.image_origin.y()
        cx = ox + img_pos[0]
        cy = oy + img_pos[1]

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(10, 10, 10, 180), 1.4))
        r = self.brush_size
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

    def _apply_tool_at(self, img_pos: tuple[float, float], delta: tuple[float, float]) -> bool:
        if not self.has_image:
            return False
        w, h = self.display_size
        return apply_tool_step(
            self.mesh,
            self.tool,
            img_pos,
            delta,
            self.brush_size,
            self.brush_strength,
            w,
            h,
            twirl_ccw=self.twirl_ccw,
        )

    def _rerender_display(self) -> None:
        if not self.has_image or self.display_rgba is None:
            return

        w, h = self.display_size
        warped = warp_image(self.display_rgba, self.mesh, w, h)
        self.rendered_qimage = rgba_array_to_qimage(warped)
        self.update()

    def _update_display_source(self) -> None:
        if self.original_qimage is None:
            return

        scaled = scale_to_fit(self.original_qimage, max(1, self.width() - CANVAS_PADDING), max(1, self.height() - CANVAS_PADDING))
        self.display_rgba = qimage_to_rgba_array(scaled)
        self.display_size = (scaled.width(), scaled.height())
        self._refresh_image_origin()

    def _refresh_image_origin(self) -> None:
        w, h = self.display_size
        self.image_origin = QPoint((self.width() - w) // 2, (self.height() - h) // 2)

    def _widget_to_image(self, x: float, y: float) -> tuple[float, float] | None:
        if not self.has_image:
            return None
        ox = self.image_origin.x()
        oy = self.image_origin.y()
        w, h = self.display_size

        ix = x - ox
        iy = y - oy
        if 0 <= ix < w and 0 <= iy < h:
            return float(ix), float(iy)
        return None

    def _point_inside_image(self, img_pos: tuple[float, float]) -> bool:
        w, h = self.display_size
        return 0 <= img_pos[0] < w and 0 <= img_pos[1] < h

    def _emit_history_state(self) -> None:
        self.history_state_changed.emit(self.history.can_undo, self.history.can_redo)
