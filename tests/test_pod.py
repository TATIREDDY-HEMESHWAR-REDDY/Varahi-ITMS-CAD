import copy
import json
import math
import shutil
from pathlib import Path

import pytest

from varahi.pod import ConfigError, PodConfig, build

import FreeCAD  # path set up by varahi.pod

CONFIG = Path(__file__).resolve().parent.parent / "configs" / "lidar_pod_v1.json"
RAW = json.loads(CONFIG.read_text())
V = FreeCAD.Vector


@pytest.fixture(scope="module")
def pod():
    cfg = PodConfig.from_dict(RAW)
    return cfg, build(cfg)["shell"]


def solid_at(shell, x, y, z):
    return shell.isInside(V(x, y, z), 1e-6, True)


def with_change(**changes):
    raw = copy.deepcopy(RAW)
    raw["pod"].update(changes)
    return raw


# ---- geometry -------------------------------------------------------------

def test_shell_is_one_valid_solid(pod):
    _, shell = pod
    assert shell.isValid() and len(shell.Solids) == 1


def test_walls_floor_and_roof_are_all_wall_thickness(pod):
    cfg, shell = pod
    t, L, W, H = cfg.wall, cfg.length, cfg.width, cfg.height
    # Away from any cut-out: material inside every wall, empty just past it.
    for x, y, z in [(t / 2, W / 2, H / 2), (L - t / 2, W / 2, H / 2), (L / 2, t / 2, H / 2), (L / 2, W - t / 2, H / 2), (30, 30, t / 2), (30, 30, H - t / 2)]:
        assert solid_at(shell, x, y, z), (x, y, z)
    for x, y, z in [(t + 0.5, W / 2, H / 2), (30, 30, t + 0.5), (30, 30, H - t - 0.5)]:
        assert not solid_at(shell, x, y, z), (x, y, z)


def test_window_is_centred_where_configured_and_only_in_the_roof(pod):
    cfg, shell = pod
    x, y, r, H, t = cfg.window_x, cfg.window_y, cfg.window_radius, cfg.height, cfg.wall
    assert not solid_at(shell, x, y, H - t / 2)                 # centre is open
    assert not solid_at(shell, x + r - 0.5, y, H - t / 2)       # just inside the edge is open
    assert solid_at(shell, x + r + 0.5, y, H - t / 2)           # just outside the edge is roof
    assert solid_at(shell, x, y, t / 2)                          # floor under the window is intact


def test_mount_holes_are_centred_and_only_in_the_floor(pod):
    cfg, shell = pod
    for h in cfg.holes:
        r = h.diameter / 2
        assert not solid_at(shell, h.x, h.y, cfg.wall / 2)
        assert solid_at(shell, h.x + r + 0.5, h.y, cfg.wall / 2)
        assert solid_at(shell, h.x, h.y, cfg.height - cfg.wall / 2)  # roof above is intact


def test_volume_matches_hand_calculation(pod):
    cfg, shell = pod
    L, W, H, t = cfg.length, cfg.width, cfg.height, cfg.wall
    expected = L * W * H - (L - 2 * t) * (W - 2 * t) * (H - 2 * t)
    expected -= math.pi * cfg.window_radius**2 * t
    expected -= sum(math.pi * (h.diameter / 2) ** 2 * t for h in cfg.holes)
    assert shell.Volume == pytest.approx(expected, rel=1e-6)


def test_sensor_placeholders_are_centred_on_their_offsets():
    cfg = PodConfig.from_dict(RAW)
    shapes = build(cfg)
    for name, centre in (("lidar", cfg.lidar), ("camera", cfg.camera)):
        c = shapes[name].BoundBox.Center
        assert (c.x, c.y, c.z) == pytest.approx(centre)


# ---- validation -----------------------------------------------------------

@pytest.mark.parametrize(
    "changes, message",
    [
        ({"wall_thickness_mm": 60}, "no space inside"),
        ({"window_radius_mm": 80}, "Window"),
        ({"mount_holes": [{"x_mm": 1, "y_mm": 1, "diameter_mm": 6}]}, "Mount hole 1"),
        ({"mount_holes": [{"x_mm": 20, "y_mm": 20, "diameter_mm": 6}, {"x_mm": 23, "y_mm": 20, "diameter_mm": 6}]}, "overlap"),
        ({"length_mm": -5}, "positive"),
        ({"material": "unobtainium"}, "Unknown material"),
    ],
)
def test_invalid_configs_are_rejected_with_a_clear_message(changes, message):
    with pytest.raises(ConfigError, match=message):
        PodConfig.from_dict(with_change(**changes))


def test_sensor_outside_the_pod_is_rejected():
    raw = copy.deepcopy(RAW)
    raw["pod"]["sensor_offsets"]["lidar_z_mm"] = 95
    with pytest.raises(ConfigError, match="LiDAR"):
        PodConfig.from_dict(raw)


def test_missing_field_is_reported():
    raw = copy.deepcopy(RAW)
    del raw["pod"]["height_mm"]
    with pytest.raises(ConfigError, match="height_mm"):
        PodConfig.from_dict(raw)


# ---- end to end through freecadcmd -----------------------------------------

@pytest.mark.skipif(not shutil.which("freecadcmd"), reason="FreeCAD not installed")
def test_export_writes_step_stl_and_report(tmp_path):
    from varahi.runner import export_with_freecad

    info = export_with_freecad(CONFIG, tmp_path)
    step = tmp_path / info["files"]["step"]
    stl = tmp_path / info["files"]["stl"]
    assert step.read_text().startswith("ISO-10303-21")
    assert stl.stat().st_size > 1000 and info["files"]["stl_facets"] > 100
    assert info["valid_solid"] is True
    assert info["mass_g"] == pytest.approx(info["shell_volume_cm3"] * 2.70, abs=0.1)
    assert (tmp_path / "LiDAR_Pod_v1_report.txt").read_text().startswith("Pod: LiDAR_Pod_v1")


def test_cli_rejects_bad_config_without_starting_freecad(tmp_path, capsys):
    from generate import main

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(with_change(window_radius_mm=200)))
    assert main([str(bad), "-o", str(tmp_path / "out")]) == 2
    assert "Window" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
