"""Generate an ITMS sensor pod from a JSON config.

    python3 generate.py configs/lidar_pod_v1.json -o output/ [--preview]

Writes <id>.step (shell + LiDAR/camera placeholders), <id>.stl (shell, for 3D printing),
<id>_report.json / .txt (sizes, volume, mass), and optionally <id>_preview.png.
Needs FreeCAD installed (exports run through `freecadcmd`).
"""

import argparse
import json
import sys

from varahi.pod import ConfigError, PodConfig
from varahi.runner import export_with_freecad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", help="pod JSON config")
    ap.add_argument("-o", "--out", default="output", help="output folder (default: output/)")
    ap.add_argument("--preview", action="store_true", help="also render a PNG preview (needs matplotlib)")
    args = ap.parse_args(argv)

    try:
        cfg = PodConfig.load(args.config)  # validate before starting FreeCAD
    except (ConfigError, FileNotFoundError, json.JSONDecodeError) as err:
        print(f"Config error: {err}", file=sys.stderr)
        return 2

    try:
        info = export_with_freecad(args.config, args.out)
    except RuntimeError as err:
        print(err, file=sys.stderr)
        return 1
    print(f"{info['id']}: {info['shell_volume_cm3']} cm3, {info['mass_g']} g {cfg.material}, valid solid: {info['valid_solid']}")
    print(f"Wrote {args.out}/{info['files']['step']}, {info['files']['stl']} ({info['files']['stl_facets']} facets) and a report")
    if args.preview:
        from varahi.preview import render

        print(f"Preview: {render(cfg, f'{args.out}/{cfg.id}_preview.png')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
