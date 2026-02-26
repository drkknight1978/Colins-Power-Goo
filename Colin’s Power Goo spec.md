# Colin’s Power Goo
## MVP Specification v1.0

---

# 1. Overview

**Colin’s Power Goo** is a playful image manipulation application that allows users to distort images using goo-like brush tools.

The application will:
- Run on macOS initially
- Be built in Python using PySide6 (Qt)
- Be architected for future cross-platform compatibility (Windows/Linux)

The UI will be bright, friendly, and suitable for a 10-year-old vibe with large buttons and attractive colours.

---

# 2. MVP Scope (Strict Boundary)

## Included in MVP

- Load image (PNG, JPG, BMP)
- Automatically scale image to fit canvas (maintain aspect ratio)
- Deformable mesh-based warp engine
- Brush-based distortion tools:
  - Pull
  - Push
  - Twirl
  - Pinch/Bulge
- Brush size control
- Brush strength control
- Grid Edit mode (toggle visibility and direct manipulation)
- Freeze/Anchor brush
- Undo (minimum 50 steps)
- Redo
- Reset to original
- Export PNG/JPG
- Export at:
  - Original resolution
  - Canvas resolution

## Explicitly Excluded (Post-MVP)

- Sound effects
- Stickers / stamps
- Animated GIF export
- Stroke replay recording
- Advanced shader effects
- Social sharing integrations
- Particle or slime effects

These features must be ignored during MVP development.

---

# 3. Architecture

## 3.1 Core Technology

- Language: Python 3.11+
- GUI: PySide6 (Qt)
- Rendering (MVP): CPU-based mesh resampling
- Future upgrade path: OpenGL shader warp (QOpenGLWidget)

---

# 4. Data Model

## 4.1 Image State

- `OriginalImage`
  - Immutable source image
- `DisplayImage`
  - Scaled image fitted to canvas
- `CurrentMesh`
  - Active deformable mesh

---

## 4.2 Mesh Structure

The image is overlaid with a deformable grid.

### Mesh Properties:
- `base_points` (regular grid positions)
- `current_points` (warped positions)
- `locked_mask` (boolean grid for freeze brush)

### Default Grid Resolution:
- 40 x 40 (configurable constant)
- Designed for smooth interaction on 12MP images

---

# 5. Warp Engine

## 5.1 General Behaviour

- Tools apply displacement forces to mesh control points.
- Displacement uses radial falloff based on brush radius.
- After displacement, apply smoothing/relaxation step to maintain goo-like behaviour.
- Mesh points influence neighbouring points (spring-like cohesion).

---

# 6. Tools (MVP)

All tools operate via brush system with adjustable size and strength.

## 6.1 Pull
- Moves mesh toward cursor drag direction.

## 6.2 Push
- Moves mesh away from cursor drag direction.

## 6.3 Twirl
- Rotates mesh around cursor centre.
- Direction toggle optional.

## 6.4 Pinch / Bulge
- Pinch: pulls mesh inward radially.
- Bulge: pushes mesh outward radially.

## 6.5 Freeze Brush
- Marks mesh points as locked.
- Locked points do not move.
- Absolute lock (no partial movement).

---

# 7. Grid Edit Mode

- Toggle visibility of mesh grid.
- Show control points and connecting lines.
- Allow direct dragging of control points.
- Locked points visually distinguished.

---

# 8. Undo / Redo

- Store mesh state snapshots.
- Minimum history depth: 50 states.
- Snapshot stored at end of each completed stroke.
- Reset clears history.

---

# 9. Canvas Behaviour

## 9.1 Scaling
- Image scales to fit canvas on load.
- Maintain aspect ratio.
- No distortion from scaling.

## 9.2 Window Resize
- Canvas re-fits image dynamically.
- Mesh re-maps accordingly.

## 9.3 Zoom/Pan
- Not included in MVP.

---

# 10. UI Layout

## 10.1 Layout Regions

Left Panel:
- Large colourful tool buttons

Right Panel:
- Brush size slider
- Strength slider
- Tool-specific controls

Top Bar:
- Open
- Export
- Undo
- Redo
- Reset

Centre:
- Canvas (work area)

---

# 11. Export

## 11.1 Export Options
- PNG
- JPG

## 11.2 Resolution Options
- Original image resolution (warp applied to original)
- Canvas resolution (WYSIWYG)

---

# 12. Performance Targets

- Smooth interaction on:
  - 1024x1024 images
  - 12MP images (acceptable interactive rate)
- Minimum 30 FPS visual responsiveness during warp.

---

# 13. Success Criteria (MVP Complete When)

- Image loads and scales correctly.
- All tools produce visible, coherent mesh deformation.
- Undo/Redo functions reliably.
- Freeze brush prevents movement.
- Exported image matches visible warp.
- No crashes during normal operation.

---

# 14. Future Enhancements (Post-MVP Roadmap)

- Sound effects (boing, squelch, pop)
- Stickers and stamps
- Stroke recording and replay
- Animated before/after GIF export
- OpenGL shader acceleration
- Zoom & pan
- Touch support
- Multi-platform packaging

---

END OF MVP SPEC v1.0