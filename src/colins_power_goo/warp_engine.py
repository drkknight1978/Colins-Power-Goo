from __future__ import annotations

import numpy as np

from .mesh import Mesh
from .types import Tool


def apply_tool_step(
    mesh: Mesh,
    tool: Tool,
    center_xy: tuple[float, float],
    delta_xy: tuple[float, float],
    radius: float,
    strength: float,
    image_width: int,
    image_height: int,
    *,
    twirl_ccw: bool = True,
) -> bool:
    """Apply one interactive brush step and return True if mesh changed."""
    radius = max(1.0, float(radius))
    strength = float(np.clip(strength, 0.0, 1.0))
    cx, cy = center_xy
    dx_drag, dy_drag = delta_xy

    points_px = mesh.pixel_points(image_width, image_height)
    rel = points_px - np.array([cx, cy], dtype=np.float32)
    dist = np.hypot(rel[..., 0], rel[..., 1])
    inside = dist <= radius

    if tool is Tool.FREEZE:
        before = mesh.locked_mask.copy()
        mesh.locked_mask |= inside
        return not np.array_equal(before, mesh.locked_mask)

    movable = inside & ~mesh.locked_mask
    if not np.any(movable):
        return False

    falloff = 1.0 - (dist / radius)
    falloff = np.clip(falloff, 0.0, 1.0)
    w = falloff * falloff * (0.15 + 0.85 * strength)

    disp = np.zeros_like(points_px, dtype=np.float32)

    if tool is Tool.PULL:
        disp[..., 0] = dx_drag * w
        disp[..., 1] = dy_drag * w
    elif tool is Tool.PUSH:
        disp[..., 0] = -dx_drag * w
        disp[..., 1] = -dy_drag * w
    elif tool is Tool.TWIRL:
        mag_drag = np.hypot(dx_drag, dy_drag)
        speed = np.clip(0.2 + (mag_drag / 35.0), 0.2, 1.2)
        tangential = np.stack((-rel[..., 1], rel[..., 0]), axis=-1)
        norm = np.maximum(dist, 1e-4)[..., None]
        unit = tangential / norm
        sign = 1.0 if twirl_ccw else -1.0
        mag = (radius - dist) * 0.14 * strength * speed
        mag = np.clip(mag, 0.0, None)
        disp = unit * (mag[..., None] * sign)
    elif tool in (Tool.PINCH, Tool.BULGE):
        unit = rel / np.maximum(dist, 1e-4)[..., None]
        # Mesh is used as a destination->source map during sampling, so the
        # visual pinch/bulge effect is opposite of direct point motion.
        sign = 1.0 if tool is Tool.PINCH else -1.0
        mag = (radius - dist) * 0.18 * strength
        mag = np.clip(mag, 0.0, None)
        disp = unit * (mag[..., None] * sign)
    else:
        return False

    sx = max(image_width - 1, 1)
    sy = max(image_height - 1, 1)
    disp_norm = disp / np.array([sx, sy], dtype=np.float32)

    before = mesh.current_points.copy()
    mesh.current_points[movable] += disp_norm[movable]
    apply_relaxation(mesh, amount=0.12)
    mesh.clamp()
    return not np.array_equal(before, mesh.current_points)


def apply_relaxation(mesh: Mesh, amount: float = 0.12) -> None:
    """Light spring-like smoothing for goo cohesion."""
    amount = float(np.clip(amount, 0.0, 1.0))
    if amount <= 0:
        return

    pts = mesh.current_points
    smoothed = pts.copy()

    smoothed[1:-1, 1:-1] = (
        pts[:-2, 1:-1] + pts[2:, 1:-1] + pts[1:-1, :-2] + pts[1:-1, 2:]
    ) * 0.25

    movable = ~mesh.locked_mask
    movable[0, :] = False
    movable[-1, :] = False
    movable[:, 0] = False
    movable[:, -1] = False

    pts[movable] = pts[movable] * (1.0 - amount) + smoothed[movable] * amount


def drag_mesh_point(
    mesh: Mesh,
    row: int,
    col: int,
    delta_xy: tuple[float, float],
    image_width: int,
    image_height: int,
) -> bool:
    """Directly drag a single mesh control point by a pixel delta.

    Returns True if the point moved, False if it was locked or clamping kept
    it in place.
    """
    if mesh.locked_mask[row, col]:
        return False

    sx = max(image_width - 1, 1)
    sy = max(image_height - 1, 1)
    dx, dy = delta_xy
    delta_norm = np.array([dx / sx, dy / sy], dtype=np.float32)

    before = mesh.current_points[row, col].copy()
    mesh.current_points[row, col] += delta_norm
    mesh.clamp()
    return not np.array_equal(before, mesh.current_points[row, col])


def warp_image(
    source_rgba: np.ndarray,
    mesh: Mesh,
    out_width: int,
    out_height: int,
) -> np.ndarray:
    """Render warped image using bilinear sampling over mesh quads."""
    out_width = max(1, int(out_width))
    out_height = max(1, int(out_height))
    src_h, src_w, _ = source_rgba.shape

    dest = np.empty((out_height, out_width, 4), dtype=np.uint8)

    base_x = np.linspace(0.0, out_width - 1, mesh.cols, dtype=np.float32)
    base_y = np.linspace(0.0, out_height - 1, mesh.rows, dtype=np.float32)

    x_edges = np.linspace(0.0, out_width, mesh.cols, dtype=np.float32)
    y_edges = np.linspace(0.0, out_height, mesh.rows, dtype=np.float32)

    x_idx = np.rint(x_edges).astype(int)
    y_idx = np.rint(y_edges).astype(int)
    x_idx[0], x_idx[-1] = 0, out_width
    y_idx[0], y_idx[-1] = 0, out_height
    x_idx = np.maximum.accumulate(x_idx)
    y_idx = np.maximum.accumulate(y_idx)

    src_scale = np.array([max(src_w - 1, 1), max(src_h - 1, 1)], dtype=np.float32)
    src_pts = mesh.current_points * src_scale

    for gy in range(mesh.rows - 1):
        y_start = y_idx[gy]
        y_end = y_idx[gy + 1]
        if y_end <= y_start:
            continue

        y0 = base_y[gy]
        y1 = base_y[gy + 1]
        ys = np.arange(y_start, y_end, dtype=np.float32)
        if ys.size == 0:
            continue
        v = (ys - y0) / max(y1 - y0, 1e-5)

        for gx in range(mesh.cols - 1):
            x_start = x_idx[gx]
            x_end = x_idx[gx + 1]
            if x_end <= x_start:
                continue

            x0 = base_x[gx]
            x1 = base_x[gx + 1]
            xs = np.arange(x_start, x_end, dtype=np.float32)
            if xs.size == 0:
                continue
            u = (xs - x0) / max(x1 - x0, 1e-5)

            uu, vv = np.meshgrid(u, v)
            inv_u = 1.0 - uu
            inv_v = 1.0 - vv

            p00 = src_pts[gy, gx]
            p10 = src_pts[gy, gx + 1]
            p01 = src_pts[gy + 1, gx]
            p11 = src_pts[gy + 1, gx + 1]

            sx = (
                p00[0] * inv_u * inv_v
                + p10[0] * uu * inv_v
                + p01[0] * inv_u * vv
                + p11[0] * uu * vv
            )
            sy = (
                p00[1] * inv_u * inv_v
                + p10[1] * uu * inv_v
                + p01[1] * inv_u * vv
                + p11[1] * uu * vv
            )

            patch = _sample_bilinear(source_rgba, sx, sy)
            dest[y_start:y_end, x_start:x_end] = patch

    return dest


def _sample_bilinear(image: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    h, w, _ = image.shape
    x = np.clip(x, 0.0, w - 1.0)
    y = np.clip(y, 0.0, h - 1.0)

    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    x1 = np.clip(x0 + 1, 0, w - 1)
    y1 = np.clip(y0 + 1, 0, h - 1)

    dx = (x - x0).astype(np.float32)
    dy = (y - y0).astype(np.float32)

    ia = image[y0, x0].astype(np.float32)
    ib = image[y0, x1].astype(np.float32)
    ic = image[y1, x0].astype(np.float32)
    id_ = image[y1, x1].astype(np.float32)

    wa = (1.0 - dx) * (1.0 - dy)
    wb = dx * (1.0 - dy)
    wc = (1.0 - dx) * dy
    wd = dx * dy

    out = (
        ia * wa[..., None]
        + ib * wb[..., None]
        + ic * wc[..., None]
        + id_ * wd[..., None]
    )
    return np.clip(out, 0, 255).astype(np.uint8)
