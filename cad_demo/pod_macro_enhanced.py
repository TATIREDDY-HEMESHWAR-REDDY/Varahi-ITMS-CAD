# pod_macro_enhanced.py
# Enhanced FreeCAD macro to build a parametric ITMS pod (LiDAR + camera placeholders),
# export STEP, STL and a small report.
import FreeCAD, Part, os, json, math
try:
    import Mesh
except Exception:
    Mesh = None

# ---- CONFIG: change if you used a different folder
work_dir = r"C:\Users\ANSAPR\Desktop\VarahiITMS\cad_demo"
json_path = os.path.join(work_dir, "pod.json")
out_step = os.path.join(work_dir, "pod_generated.step")
out_stl = os.path.join(work_dir, "pod_generated.stl")
report_path = os.path.join(work_dir, "pod_report.txt")

# Create folder if not exists
if not os.path.exists(work_dir):
    os.makedirs(work_dir)

# Load JSON
with open(json_path, 'r') as f:
    cfg = json.load(f)

p = cfg['pod']
L = float(p['length_mm']); W = float(p['width_mm']); H = float(p['height_mm'])
t = float(p.get('wall_thickness_mm', 3.0))
win_r = float(p['window_radius_mm'])
win_x = float(p.get('window_offset_x_mm', L/2.0))
win_y = float(p.get('window_offset_y_mm', W/2.0))

# Create new document
doc_name = "PodDoc"
if FreeCAD.ActiveDocument is None or FreeCAD.ActiveDocument.Name != doc_name:
    doc = FreeCAD.newDocument(doc_name)
else:
    doc = FreeCAD.ActiveDocument

# Make outer box
outer_box = Part.makeBox(L, W, H)
outer_box.translate(FreeCAD.Vector(0, 0, 0))

# Make inner box (hollow)
inner_box = Part.makeBox(max(L-2*t,1), max(W-2*t,1), max(H - t,1))
inner_box.translate(FreeCAD.Vector(t, t, t/2.0))

pod_shell = outer_box.cut(inner_box)

# Window cut (cylinder)
win_cyl = Part.makeCylinder(win_r, H+10)
# center the cylinder at (win_x, win_y)
win_cyl.translate(FreeCAD.Vector(win_x - win_r, win_y - win_r, -5))
pod_shell = pod_shell.cut(win_cyl)

# Mount holes
for mh in p.get('mount_holes', []):
    hx = float(mh['x_mm']); hy = float(mh['y_mm']); hd = float(mh.get('diameter_mm', 6))
    hole = Part.makeCylinder(hd/2.0, H+10)
    hole.translate(FreeCAD.Vector(hx - hd/2.0, hy - hd/2.0, -5))
    pod_shell = pod_shell.cut(hole)

# Create a small pocket at top center for lid
pocket_w = L * 0.5
pocket_h = 6
pocket = Part.makeBox(pocket_w, W, pocket_h)
pocket.translate(FreeCAD.Vector((L-pocket_w)/2.0, 0, H - pocket_h))
pod_shell = pod_shell.cut(pocket)

# Show pod shell
part_obj = doc.addObject("Part::Feature", "PodShell")
part_obj.Shape = pod_shell
doc.recompute()

# Add visual placeholders (do not cut): LiDAR (cylinder) and Camera (box)
lidar_r = 15
lidar_h = 30
lidar_x = p['sensor_offsets']['lidar_x_mm'] - lidar_r
lidar_y = p['sensor_offsets']['lidar_y_mm'] - lidar_r
lidar_z = p['sensor_offsets']['lidar_z_mm'] - lidar_h/2.0
lidar = Part.makeCylinder(lidar_r, lidar_h)
lidar.translate(FreeCAD.Vector(lidar_x, lidar_y, lidar_z))
lidar_obj = doc.addObject("Part::Feature", "LiDAR_Placeholder")
lidar_obj.Shape = lidar

cam_w = 20; cam_h = 12; cam_d = 12
cam_x = p['sensor_offsets']['camera_x_mm'] - cam_w/2.0
cam_y = p['sensor_offsets']['camera_y_mm'] - cam_h/2.0
cam_z = p['sensor_offsets']['camera_z_mm'] - cam_d/2.0
camera_box = Part.makeBox(cam_w, cam_h, cam_d)
camera_box.translate(FreeCAD.Vector(cam_x, cam_y, cam_z))
cam_obj = doc.addObject("Part::Feature", "Camera_Placeholder")
cam_obj.Shape = camera_box

# Recompute and export STEP
doc.recompute()
Part.export([part_obj, lidar_obj, cam_obj], out_step)

# Robust STL export (works across FreeCAD versions)
stl_exported = False
# Preferred simple API if available
try:
    if Mesh is not None:
        Mesh.export([part_obj], out_stl)
        FreeCAD.Console.PrintMessage("STL exported via Mesh.export to: {}\n".format(out_stl))
        stl_exported = True
except Exception as e:
    FreeCAD.Console.PrintMessage("Mesh.export failed: {}\n".format(str(e)))

# Try MeshPart.meshFromShape fallback (if MeshPart module exists)
if not stl_exported:
    try:
        import MeshPart
        m2 = MeshPart.meshFromShape(Shape=part_obj.Shape, LinearDeflection=0.5, AngularDeflection=0.0, Relative=False)
        m2.write(out_stl)
        FreeCAD.Console.PrintMessage("STL exported via MeshPart to: {}\n".format(out_stl))
        stl_exported = True
    except Exception as e:
        FreeCAD.Console.PrintMessage("MeshPart fallback failed: {}\n".format(str(e)))

# Last-resort tessellate fallback
if not stl_exported:
    try:
        verts, faces = part_obj.Shape.tessellate(0.5)
        # Build Mesh.Mesh from tessellation (faces is list of tuples of 3 vertex indices)
        m = Mesh.Mesh()
        # faces here are lists of triplets of vectors; the format may vary by FreeCAD version.
        # Use Mesh.createMeshFromShape if available
        try:
            Mesh.Mesh(part_obj.Shape).write(out_stl)
            FreeCAD.Console.PrintMessage("STL exported via Mesh.Mesh(Shape) to: {}\n".format(out_stl))
            stl_exported = True
        except Exception:
            # fallback: add triangles manually (best-effort)
            for f in faces:
                try:
                    # each f element is a list of three vectors (x,y,z)
                    a = FreeCAD.Vector(f[0])
                    b = FreeCAD.Vector(f[1])
                    c = FreeCAD.Vector(f[2])
                    m.addFacet(a, b, c)
                except Exception:
                    pass
            m.write(out_stl)
            FreeCAD.Console.PrintMessage("STL exported via tessellation fallback to: {}\n".format(out_stl))
            stl_exported = True
    except Exception as e:
        FreeCAD.Console.PrintError("Final STL export fallback failed: {}\n".format(str(e)))

# Write report
report = []
report.append("Pod ID: {}".format(p['id']))
report.append("Dimensions (LxWxH) mm: {} x {} x {}".format(L, W, H))
report.append("Wall thickness (mm): {}".format(t))
report.append("Window radius mm: {}".format(win_r))
report.append("Mount holes: {}".format(len(p.get('mount_holes', []))))
report.append("LiDAR offset (mm): x={},y={},z={}".format(
    p['sensor_offsets']['lidar_x_mm'],p['sensor_offsets']['lidar_y_mm'],p['sensor_offsets']['lidar_z_mm']))
report.append("Camera offset (mm): x={},y={},z={}".format(
    p['sensor_offsets']['camera_x_mm'],p['sensor_offsets']['camera_y_mm'],p['sensor_offsets']['camera_z_mm']))
report.append("STEP exported: {}".format(out_step))
report.append("STL exported: {}".format(out_stl if stl_exported else "FAILED"))

with open(report_path, 'w') as rf:
    rf.write("\n".join(report))

FreeCAD.Console.PrintMessage("Pod generated.\nSTEP: {}\nSTL: {}\nReport: {}\n".format(out_step, out_stl if stl_exported else "FAILED", report_path))
