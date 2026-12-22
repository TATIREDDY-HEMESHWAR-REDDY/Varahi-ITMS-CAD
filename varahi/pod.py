"""Parametric ITMS sensor pod: a closed enclosure with a LiDAR window in the roof,
mounting holes in the floor, and placeholders showing where the LiDAR and camera sit.

All geometry is built with FreeCAD's Part workbench, headless (no GUI needed).
Coordinates are in millimetres with the origin at the outer bottom-left corner.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.append(os.environ.get("FREECAD_LIB", "/usr/lib/freecad/lib"))
import FreeCAD  # noqa: E402
import Part  # noqa: E402

# g/cm3, for the mass estimate in the report
DENSITY = {"AL6061": 2.70, "AL5052": 2.68, "SS304": 8.00, "ABS": 1.04, "PETG": 1.27, "PLA": 1.24, "ASA": 1.07}

# Placeholder sizes (visual only, not cut into the shell)
LIDAR_RADIUS, LIDAR_HEIGHT = 15.0, 30.0
CAMERA_SIZE = (20.0, 12.0, 12.0)  # x, y, z


class ConfigError(ValueError):
    """The pod config is invalid. The message says which value and why."""


@dataclass
class Hole:
    x: float
    y: float
    diameter: float


@dataclass
class PodConfig:
    id: str
    length: float
    width: float
    height: float
    wall: float
    window_radius: float
    window_x: float
    window_y: float
    holes: list[Hole] = field(default_factory=list)
    lidar: tuple[float, float, float] = (0, 0, 0)
    camera: tuple[float, float, float] = (0, 0, 0)
    material: str = "AL6061"

    @classmethod
    def from_dict(cls, raw: dict) -> "PodConfig":
        try:
            p = raw["pod"]
            L, W = float(p["length_mm"]), float(p["width_mm"])
            s = p["sensor_offsets"]
            cfg = cls(
                id=str(p.get("id", "pod")),
                length=L,
                width=W,
                height=float(p["height_mm"]),
                wall=float(p.get("wall_thickness_mm", 3.0)),
                window_radius=float(p["window_radius_mm"]),
                window_x=float(p.get("window_offset_x_mm", L / 2)),
                window_y=float(p.get("window_offset_y_mm", W / 2)),
                holes=[Hole(float(h["x_mm"]), float(h["y_mm"]), float(h.get("diameter_mm", 6))) for h in p.get("mount_holes", [])],
                lidar=(float(s["lidar_x_mm"]), float(s["lidar_y_mm"]), float(s["lidar_z_mm"])),
                camera=(float(s["camera_x_mm"]), float(s["camera_y_mm"]), float(s["camera_z_mm"])),
                material=str(p.get("material", "AL6061")),
            )
        except KeyError as err:
            raise ConfigError(f"Missing required field: {err.args[0]}") from None
        except (TypeError, ValueError) as err:
            raise ConfigError(f"Invalid number in config: {err}") from None
        cfg.validate()
        return cfg

    @classmethod
    def load(cls, path: str | Path) -> "PodConfig":
        return cls.from_dict(json.loads(Path(path).read_text()))

    def validate(self) -> None:
        L, W, H, t = self.length, self.width, self.height, self.wall
        if min(L, W, H, t, self.window_radius) <= 0:
            raise ConfigError("Dimensions, wall thickness and window radius must be positive")
        if 2 * t >= min(L, W, H):
            raise ConfigError(f"Wall thickness {t} mm leaves no space inside a {L}x{W}x{H} mm pod")
        if self.material not in DENSITY:
            raise ConfigError(f"Unknown material '{self.material}'. Known: {', '.join(DENSITY)}")

        def inside(name, x, y, r):
            if not (t + r <= x <= L - t - r and t + r <= y <= W - t - r):
                raise ConfigError(f"{name} at ({x}, {y}) with radius {r} mm cuts into the side walls or sits outside the pod")

        inside("Window", self.window_x, self.window_y, self.window_radius)
        for i, h in enumerate(self.holes, 1):
            if h.diameter <= 0:
                raise ConfigError(f"Mount hole {i} needs a positive diameter")
            inside(f"Mount hole {i}", h.x, h.y, h.diameter / 2)
        for a, b in [(i, j) for i in range(len(self.holes)) for j in range(i + 1, len(self.holes))]:
            ha, hb = self.holes[a], self.holes[b]
            if ((ha.x - hb.x) ** 2 + (ha.y - hb.y) ** 2) ** 0.5 < (ha.diameter + hb.diameter) / 2:
                raise ConfigError(f"Mount holes {a + 1} and {b + 1} overlap")

        lx, ly, lz = self.lidar
        inside("LiDAR", lx, ly, LIDAR_RADIUS)
        if not (t <= lz - LIDAR_HEIGHT / 2 and lz + LIDAR_HEIGHT / 2 <= H - t):
            raise ConfigError(f"LiDAR height z={lz} mm doesn't fit between floor and roof")
        cx, cy, cz = self.camera
        cw, cd, ch = CAMERA_SIZE
        if not (t <= cx - cw / 2 and cx + cw / 2 <= L - t and t <= cy - cd / 2 and cy + cd / 2 <= W - t and t <= cz - ch / 2 and cz + ch / 2 <= H - t):
            raise ConfigError(f"Camera at ({cx}, {cy}, {cz}) doesn't fit inside the pod")


def build(cfg: PodConfig) -> dict:
    """Return {'shell', 'lidar', 'camera'} as Part shapes."""
    L, W, H, t = cfg.length, cfg.width, cfg.height, cfg.wall
    V = FreeCAD.Vector

    shell = Part.makeBox(L, W, H)
    cavity = Part.makeBox(L - 2 * t, W - 2 * t, H - 2 * t, V(t, t, t))  # same thickness on every side
    shell = shell.cut(cavity)

    # Window: through the roof only. makeCylinder's base is centred on the given point.
    window = Part.makeCylinder(cfg.window_radius, t + 2, V(cfg.window_x, cfg.window_y, H - t - 1))
    shell = shell.cut(window)

    # Mounting holes: through the floor only.
    for h in cfg.holes:
        shell = shell.cut(Part.makeCylinder(h.diameter / 2, t + 2, V(h.x, h.y, -1)))

    lx, ly, lz = cfg.lidar
    lidar = Part.makeCylinder(LIDAR_RADIUS, LIDAR_HEIGHT, V(lx, ly, lz - LIDAR_HEIGHT / 2))
    cx, cy, cz = cfg.camera
    cw, cd, ch = CAMERA_SIZE
    camera = Part.makeBox(cw, cd, ch, V(cx - cw / 2, cy - cd / 2, cz - ch / 2))
    return {"shell": shell.removeSplitter(), "lidar": lidar, "camera": camera}


def report(cfg: PodConfig, shapes: dict) -> dict:
    shell = shapes["shell"]
    volume_cm3 = shell.Volume / 1000
    bb = shell.BoundBox
    return {
        "id": cfg.id,
        "outer_mm": [cfg.length, cfg.width, cfg.height],
        "inner_mm": [cfg.length - 2 * cfg.wall, cfg.width - 2 * cfg.wall, cfg.height - 2 * cfg.wall],
        "wall_mm": cfg.wall,
        "material": cfg.material,
        "shell_volume_cm3": round(volume_cm3, 2),
        "mass_g": round(volume_cm3 * DENSITY[cfg.material], 1),
        "surface_area_cm2": round(shell.Area / 100, 1),
        "bounding_box_mm": [round(bb.XLength, 3), round(bb.YLength, 3), round(bb.ZLength, 3)],
        "window": {"x": cfg.window_x, "y": cfg.window_y, "radius": cfg.window_radius},
        "mount_holes": [{"x": h.x, "y": h.y, "diameter": h.diameter} for h in cfg.holes],
        "lidar_center_mm": list(cfg.lidar),
        "camera_center_mm": list(cfg.camera),
        "valid_solid": shell.isValid() and len(shell.Solids) == 1,
    }


def export(cfg: PodConfig, out_dir: str | Path, deflection: float = 0.2) -> dict:
    """Build the pod and write STEP (shell + placeholders), STL (shell) and a report."""
    import Mesh
    import MeshPart

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    shapes = build(cfg)

    step = out / f"{cfg.id}.step"
    Part.makeCompound([shapes["shell"], shapes["lidar"], shapes["camera"]]).exportStep(str(step))

    stl = out / f"{cfg.id}.stl"
    mesh = MeshPart.meshFromShape(Shape=shapes["shell"], LinearDeflection=deflection, AngularDeflection=0.3, Relative=False)
    if mesh.CountFacets == 0:
        raise RuntimeError("STL mesh came out empty")
    mesh.write(str(stl))

    info = report(cfg, shapes)
    info["files"] = {"step": step.name, "stl": stl.name, "stl_facets": mesh.CountFacets}
    (out / f"{cfg.id}_report.json").write_text(json.dumps(info, indent=2))
    lines = [
        f"Pod: {info['id']}",
        f"Outer size: {cfg.length} x {cfg.width} x {cfg.height} mm, wall {cfg.wall} mm",
        f"Inner space: {' x '.join(f'{v:g}' for v in info['inner_mm'])} mm",
        f"Material: {cfg.material}, shell volume {info['shell_volume_cm3']} cm3, mass {info['mass_g']} g",
        f"Roof window: r={cfg.window_radius} mm at ({cfg.window_x}, {cfg.window_y})",
        f"Floor mount holes: {len(cfg.holes)}",
        f"LiDAR centre: {cfg.lidar} mm, camera centre: {cfg.camera} mm",
        f"Files: {step.name}, {stl.name} ({mesh.CountFacets} facets)",
    ]
    (out / f"{cfg.id}_report.txt").write_text("\n".join(lines) + "\n")
    _ = Mesh  # imported for side effects in some FreeCAD builds
    return info
