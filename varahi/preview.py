"""Render a shaded PNG preview of the pod (shell + sensor placeholders) with matplotlib."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

from .pod import PodConfig, build  # noqa: E402

LIGHT = np.array([0.4, -0.6, 0.7]) / np.linalg.norm([0.4, -0.6, 0.7])


def _triangles(shape, deflection=0.6):
    pts, tris = shape.tessellate(deflection)
    pts = np.array([[p.x, p.y, p.z] for p in pts])
    return pts[np.array(tris)]


def _shaded(tris, rgb, alpha=1.0):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    shade = 0.45 + 0.55 * np.clip(np.abs(n @ LIGHT), 0, 1)
    colors = np.clip(np.outer(shade, rgb), 0, 1)
    return np.c_[colors, np.full(len(colors), alpha)]


def render(cfg: PodConfig, path: str | Path) -> Path:
    shapes = build(cfg)
    fig = plt.figure(figsize=(9, 5.6), dpi=130)
    views = [("Outside", 24, -58, 0.95), ("Cut-away (sensors visible)", 34, -58, 0.28)]
    for i, (title, elev, azim, shell_alpha) in enumerate(views, 1):
        ax = fig.add_subplot(1, 2, i, projection="3d")
        for name, rgb, alpha in [("shell", (0.72, 0.76, 0.82), shell_alpha), ("lidar", (0.10, 0.55, 0.85), 1.0), ("camera", (0.95, 0.55, 0.10), 1.0)]:
            tris = _triangles(shapes[name])
            ax.add_collection3d(Poly3DCollection(tris, facecolors=_shaded(tris, rgb, alpha), edgecolors="none"))
        ax.set_xlim(0, cfg.length)
        ax.set_ylim(0, cfg.width)
        ax.set_zlim(0, cfg.height)
        ax.set_box_aspect((cfg.length, cfg.width, cfg.height))
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("x (mm)", fontsize=7)
        ax.set_ylabel("y (mm)", fontsize=7)
        ax.set_zlabel("z (mm)", fontsize=7)
        ax.tick_params(labelsize=6)
    fig.suptitle(f"{cfg.id}: {cfg.length:g} x {cfg.width:g} x {cfg.height:g} mm, {cfg.material}  (blue = LiDAR, orange = camera)", fontsize=10)
    fig.tight_layout()
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    return out
