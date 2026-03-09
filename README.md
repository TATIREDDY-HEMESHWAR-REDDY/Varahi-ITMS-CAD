# Varahi ITMS - Parametric CAD Pod Generator

## 🎯 Overview
This project contains a FreeCAD macro that procedurally generates a 3D CAD model (ITMS Pod) based on a JSON configuration file. It is designed for Intelligent Traffic Management Systems (ITMS) to quickly iterate on hardware enclosures that house LiDARs and traffic cameras.

## 🚀 Key Features
- **Parametric Generation**: Uses `pod.json` to define the pod's length, width, height, wall thickness, and mounting holes.
- **Sensor Placeholders**: Automatically computes and creates exact cutouts and placeholders for LiDAR and Camera modules based on given offsets.
- **Multi-Format Export**: Programmatically exports the generated 3D model into standard CAD formats like `.step` and `.stl` for 3D printing or further CAD refinement.
- **Automated Reporting**: Generates a quick text report summarizing the pod's characteristics and sensor offsets.

## 🛠️ Technology Stack
- **FreeCAD Python API (`FreeCAD`, `Part`, `Mesh`)**: For fully headless CAD modeling.
- **Python 3.x**: Scripting language for parsing configuration and generating shapes.

## 💻 How to Run
1. Open [FreeCAD](https://www.freecadweb.org/).
2. Load the macro via `Macro -> Macros...` or open the Python Console within FreeCAD.
3. Edit the `pod_macro_enhanced.py` script to ensure `work_dir` points to your active `cad_demo` directory.
4. Execute the script (`cad_demo/pod_macro_enhanced.py` or `cad/pod_enhanced.FCMacro`).
5. Generated `.step` and `.stl` files will be output to your configured directory along with a `pod_report.txt`.
