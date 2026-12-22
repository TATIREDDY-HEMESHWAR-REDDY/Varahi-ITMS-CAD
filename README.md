# Varahi ITMS: Parametric Sensor Pod Generator

Generates the enclosure for a roadside Intelligent Traffic Management System (ITMS) sensor pod from a JSON config. The pod houses a LiDAR and a traffic camera. Change a number in the config, run one command, and you get a STEP model for CAD, an STL for 3D printing, and a report with the volume and mass.

![LiDAR pod preview](docs/preview.png)

## What it builds

- **Closed enclosure** with the same wall thickness on every side (walls, floor and roof)
- **Window in the roof** for the LiDAR, cut through the roof only
- **Mounting holes in the floor** for bolting the pod to a pole bracket
- **LiDAR and camera placeholders** at the configured positions, so you can check clearances
- **Report** with outer and inner size, shell volume, surface area and mass for the chosen material (AL6061, AL5052, SS304, ABS, PETG, PLA, ASA)

Configs are checked before anything is built. If a hole would cut into a side wall, two holes overlap, the window is wider than the roof, a sensor wouldn't fit inside, or the walls leave no room, it stops with a clear message.

## Usage

Needs FreeCAD (tested with 1.1.3 on Python 3.14). The exports run through `freecadcmd`, so no GUI is needed.

```bash
sudo apt install freecad
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python generate.py configs/lidar_pod_v1.json -o output --preview
```

```
LiDAR_Pod_v1: 337.95 cm3, 912.5 g AL6061, valid solid: True
Wrote output/LiDAR_Pod_v1.step, LiDAR_Pod_v1.stl (884 facets) and a report
Preview: output/LiDAR_Pod_v1_preview.png
```

To open the pod in the FreeCAD GUI instead: **Macro > Macros... > `cad/pod_enhanced.FCMacro` > Execute**, then pick a config. The macro uses the same geometry code as the command-line tool.

## Config

`configs/lidar_pod_v1.json` (all values in mm, origin at the outer bottom-left corner):

| Field | Meaning |
|---|---|
| `length_mm`, `width_mm`, `height_mm` | Outer size |
| `wall_thickness_mm` | Thickness of walls, floor and roof |
| `window_radius_mm`, `window_offset_x_mm`, `window_offset_y_mm` | Roof window (centre point) |
| `mount_holes[]` | Floor holes: `x_mm`, `y_mm` (centre), `diameter_mm` |
| `sensor_offsets` | LiDAR and camera centre points |
| `material` | Used for the mass estimate |

## Tests

```bash
.venv/bin/python -m pytest
```

16 tests check the geometry directly:

- every wall, the floor and the roof have the configured thickness
- the window and holes are centred exactly where configured
- the window goes through the roof but not the floor, and the holes through the floor but not the roof
- the volume matches a hand calculation
- the sensor placeholders are centred on their offsets
- bad configs are rejected
- a full STEP/STL export through FreeCAD works

## Changes from the first version

The original macro only ran inside FreeCAD on one Windows machine (hard-coded `C:\Users\...` path). It also had geometry bugs:

- The window, mounting holes and LiDAR placeholder were shifted by one radius, because FreeCAD cylinders are already centred.
- The window and holes cut through both the roof and the floor.
- The floor and roof were half the wall thickness.
- A "lid pocket" cut through both side walls.

All of these are fixed and covered by the tests above.
