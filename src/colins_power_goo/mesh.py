from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(slots=True)
class MeshSnapshot:
    points: np.ndarray
    locked: np.ndarray


class Mesh:
    """Normalized deformable mesh over an image domain."""

    def __init__(self, rows: int = 40, cols: int = 40) -> None:
        if rows < 2 or cols < 2:
            msg = "Mesh rows and cols must both be >= 2"
            raise ValueError(msg)
        self.rows = rows
        self.cols = cols

        xs = np.linspace(0.0, 1.0, cols, dtype=np.float32)
        ys = np.linspace(0.0, 1.0, rows, dtype=np.float32)
        gx, gy = np.meshgrid(xs, ys)
        self.base_points = np.stack((gx, gy), axis=-1)
        self.current_points = self.base_points.copy()
        self.locked_mask = np.zeros((rows, cols), dtype=bool)

    def reset(self) -> None:
        self.current_points[...] = self.base_points
        self.locked_mask[...] = False

    def clear_locks(self) -> None:
        self.locked_mask[...] = False

    def snapshot(self) -> MeshSnapshot:
        return MeshSnapshot(
            points=self.current_points.copy(),
            locked=self.locked_mask.copy(),
        )

    def restore(self, snapshot: MeshSnapshot) -> None:
        self.current_points[...] = snapshot.points
        self.locked_mask[...] = snapshot.locked

    def pixel_points(self, width: int, height: int, *, use_base: bool = False) -> np.ndarray:
        points = self.base_points if use_base else self.current_points
        sx = max(width - 1, 1)
        sy = max(height - 1, 1)
        scale = np.array([sx, sy], dtype=np.float32)
        return points * scale

    def clamp(self, min_value: float = -0.5, max_value: float = 1.5) -> None:
        np.clip(self.current_points, min_value, max_value, out=self.current_points)

    def nearest_point_index(
        self,
        x: float,
        y: float,
        width: int,
        height: int,
        max_distance: float = 10.0,
    ) -> tuple[int, int] | None:
        pts = self.pixel_points(width, height)
        dx = pts[..., 0] - x
        dy = pts[..., 1] - y
        d2 = dx * dx + dy * dy
        idx = np.argmin(d2)
        row, col = np.unravel_index(idx, d2.shape)
        if d2[row, col] <= max_distance * max_distance:
            return int(row), int(col)
        return None
