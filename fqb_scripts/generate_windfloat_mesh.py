
import bpy
import bmesh
import os
import math

from collections import Counter

# ==========================================
# PARAMETERS
# ==========================================

INPUT_DIR = os.path.expanduser("~/vessel_bathymetry")

XYZ_FILE = os.path.join(INPUT_DIR, "windfloat_seabed.xyz")

OBJECT_NAME = "windfloat_seabed"

SIDE_LENGTH = 7000.0

# Vertical amplification of bathymetric features
# 1.0 = original bathymetry
# 3.0 = amplified bathymetry
# 5.0 = strongly amplified bathymetry

VERTICAL_EXAGGERATION = 3.0

# Constant vertical thickness of the solid
THICKNESS = 2.0

# Vertical correction relative to sea level
Z_OFFSET = 0.0

# Automatically export STL after generation
EXPORT_STL = False

STL_FILE = os.path.join(
    INPUT_DIR,
    "windfloat_seabed_enhanced.stl"
)

# ==========================================
# VALIDATE PARAMETERS
# ==========================================

if VERTICAL_EXAGGERATION <= 0:
    raise ValueError("Invalid vertical exaggeration")

if THICKNESS <= 0:
    raise ValueError("Thickness must be positive")

if not os.path.isfile(XYZ_FILE):
    raise FileNotFoundError(XYZ_FILE)

# ==========================================
# LOAD XYZ DATA
# ==========================================

points = []

with open(XYZ_FILE, "r") as f:

    for line in f:

        if not line.strip():
            continue

        x, y, z = map(float, line.split())

        if not all(math.isfinite(v) for v in (x, y, z)):
            raise RuntimeError("Invalid XYZ coordinates")

        points.append((x, y, z + Z_OFFSET))

if not points:
    raise RuntimeError("Empty XYZ file")

# ==========================================
# DETECT ORIGINAL GRID
# ==========================================

xs = sorted(set(p[0] for p in points))
ys = sorted(set(p[1] for p in points))

nx = len(xs)
ny = len(ys)

if nx < 2 or ny < 2:
    raise RuntimeError("Invalid raster grid")

dx = (xs[-1] - xs[0]) / (nx - 1)
dy = (ys[-1] - ys[0]) / (ny - 1)

if len(points) != nx * ny:
    raise RuntimeError("Incomplete raster grid")

if abs(nx * dx - SIDE_LENGTH) > 0.1:
    raise RuntimeError("Unexpected X dimension")

if abs(ny * dy - SIDE_LENGTH) > 0.1:
    raise RuntimeError("Unexpected Y dimension")

grid = {
    (x, y): z
    for x, y, z in points
}

if len(grid) != nx * ny:
    raise RuntimeError("Duplicate raster points")

print("Original grid:", nx, "x", ny)
print("Raster resolution:", dx, dy)

# ==========================================
# ORIGINAL BATHYMETRIC STATISTICS
# ==========================================

original_z = [p[2] for p in points]

z_mean = sum(original_z) / len(original_z)

original_z_min = min(original_z)
original_z_max = max(original_z)

original_variation = (
    original_z_max - original_z_min
)

print("Original mean elevation:", z_mean)
print("Original minimum Z:", original_z_min)
print("Original maximum Z:", original_z_max)
print("Original variation:", original_variation)

# ==========================================
# EXTEND GRID TO EXACT AREA BOUNDARIES
# ==========================================

half = SIDE_LENGTH / 2.0

xs_ext = [-half] + xs + [half]
ys_ext = [-half] + ys + [half]

nx_ext = len(xs_ext)
ny_ext = len(ys_ext)

# ==========================================
# GENERATE AMPLIFIED TOP SURFACE
# ==========================================

vertices = []

for j, y in enumerate(ys_ext):

    for i, x in enumerate(xs_ext):

        # Use nearest raster sample at boundaries
        src_i = max(0, min(nx - 1, i - 1))
        src_j = max(0, min(ny - 1, j - 1))

        z_original = grid[
            (xs[src_i], ys[src_j])
        ]

        # Amplify variations around mean elevation
        z_amplified = (
            z_mean
            + VERTICAL_EXAGGERATION
            * (z_original - z_mean)
        )

        vertices.append(
            (x, y, z_amplified)
        )

# ==========================================
# CHECK AMPLIFIED BATHYMETRY
# ==========================================

z_min = min(p[2] for p in vertices)
z_max = max(p[2] for p in vertices)

amplified_variation = z_max - z_min

if z_max >= 0:
    raise RuntimeError(
        "Amplified seabed reaches sea level. "
        "Reduce VERTICAL_EXAGGERATION."
    )

print("Amplified minimum Z:", z_min)
print("Amplified maximum Z:", z_max)
print("Amplified variation:", amplified_variation)

# ==========================================
# TRIANGULATE TOP SURFACE
# ==========================================

top_faces = []

for j in range(ny_ext - 1):

    for i in range(nx_ext - 1):

        a = j * nx_ext + i
        b = a + 1
        c = b + nx_ext
        d = a + nx_ext

        top_faces.append((a, b, c))
        top_faces.append((a, c, d))

# ==========================================
# CREATE CONSTANT-THICKNESS BOTTOM SURFACE
# ==========================================

n = len(vertices)

bottom_vertices = [
    (x, y, z - THICKNESS)
    for x, y, z in vertices
]

all_vertices = vertices + bottom_vertices

faces = list(top_faces)

for face in top_faces:

    faces.append(
        tuple(i + n for i in reversed(face))
    )

# ==========================================
# IDENTIFY EXTERNAL EDGES
# ==========================================

edge_count = Counter()
edge_direction = {}

for face in top_faces:

    for k in range(len(face)):

        a = face[k]
        b = face[(k + 1) % len(face)]

        key = tuple(sorted((a, b)))

        edge_count[key] += 1
        edge_direction[key] = (a, b)

# ==========================================
# CREATE LATERAL WALLS
# ==========================================

for edge, count in edge_count.items():

    if count == 1:

        a, b = edge_direction[edge]

        faces.append(
            (b, a, a + n, b + n)
        )

# ==========================================
# REMOVE PREVIOUS SEABED OBJECT
# ==========================================

old_obj = bpy.data.objects.get(OBJECT_NAME)

if old_obj:

    old_mesh = old_obj.data

    bpy.data.objects.remove(
        old_obj,
        do_unlink=True
    )

    if (
        isinstance(old_mesh, bpy.types.Mesh)
        and old_mesh.users == 0
    ):
        bpy.data.meshes.remove(old_mesh)

# ==========================================
# CREATE BLENDER MESH
# ==========================================

mesh = bpy.data.meshes.new(
    OBJECT_NAME + "_mesh"
)

mesh.from_pydata(
    all_vertices,
    [],
    faces
)

mesh.validate()
mesh.update()

obj = bpy.data.objects.new(
    OBJECT_NAME,
    mesh
)

bpy.context.collection.objects.link(obj)

# ==========================================
# RECALCULATE NORMALS AND TRIANGULATE
# ==========================================

bm = bmesh.new()
bm.from_mesh(mesh)

bmesh.ops.recalc_face_normals(
    bm,
    faces=list(bm.faces)
)

bmesh.ops.triangulate(
    bm,
    faces=list(bm.faces)
)

non_manifold = sum(
    not e.is_manifold
    for e in bm.edges
)

volume = bm.calc_volume(signed=False)

bm.to_mesh(mesh)
bm.free()

mesh.update()

if non_manifold != 0:
    raise RuntimeError("Mesh is not watertight")

# ==========================================
# MATERIAL
# ==========================================

mat = bpy.data.materials.get(
    "Seabed_material"
)

if mat is None:

    mat = bpy.data.materials.new(
        "Seabed_material"
    )

mat.diffuse_color = (
    0.48,
    0.38,
    0.25,
    1.0
)

obj.data.materials.append(mat)

# ==========================================
# OBJECT TRANSFORM
# ==========================================

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# ==========================================
# STORE BATHYMETRIC METADATA
# ==========================================

obj["vertical_exaggeration"] = VERTICAL_EXAGGERATION
obj["vertical_thickness_m"] = THICKNESS
obj["original_mean_z"] = z_mean
obj["original_min_z"] = original_z_min
obj["original_max_z"] = original_z_max
obj["amplified_min_z"] = z_min
obj["amplified_max_z"] = z_max
obj["raster_resolution_x"] = dx
obj["raster_resolution_y"] = dy
obj["side_length_m"] = SIDE_LENGTH

# ==========================================
# SCENE SETTINGS
# ==========================================

scene = bpy.context.scene

scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

bpy.ops.object.select_all(
    action="DESELECT"
)

obj.select_set(True)

bpy.context.view_layer.objects.active = obj

bpy.context.view_layer.update()

# ==========================================
# VIEWPORT SETTINGS
# ==========================================

for screen in bpy.data.screens:

    for area in screen.areas:

        if area.type == "VIEW_3D":

            space = area.spaces.active

            space.clip_start = 0.1
            space.clip_end = 100000.0

            space.shading.type = "SOLID"
            space.shading.color_type = "MATERIAL"

            space.shading.show_cavity = True
            space.shading.cavity_type = "BOTH"

            space.shading.curvature_ridge_factor = 1.5
            space.shading.curvature_valley_factor = 1.5

# ==========================================
# OPTIONAL STL EXPORT
# ==========================================

if EXPORT_STL:

    if bpy.app.version >= (4, 2, 0):

        bpy.ops.wm.stl_export(
            filepath=STL_FILE,
            export_selected_objects=True,
            global_scale=1.0,
            forward_axis="Y",
            up_axis="Z",
            ascii_format=False
        )

    else:

        bpy.ops.export_mesh.stl(
            filepath=STL_FILE,
            use_selection=True,
            global_scale=1.0,
            axis_forward="Y",
            axis_up="Z",
            ascii=False
        )

    print("STL exported:", STL_FILE)

# ==========================================
# FINAL REPORT
# ==========================================

print("\n" + "=" * 50)
print("WINDFLOAT SEABED GENERATED")
print("=" * 50)

print("Dimensions:", tuple(obj.dimensions))
print("Location:", tuple(obj.location))
print("Scale:", tuple(obj.scale))

print("Vertices:", len(mesh.vertices))
print("Triangles:", len(mesh.polygons))
print("Non-manifold edges:", non_manifold)

print("-" * 50)

print("Original minimum Z:", original_z_min)
print("Original maximum Z:", original_z_max)
print("Original mean Z:", z_mean)
print("Original variation:", original_variation)

print("-" * 50)

print("Vertical exaggeration:", VERTICAL_EXAGGERATION)
print("Amplified minimum Z:", z_min)
print("Amplified maximum Z:", z_max)
print("Amplified variation:", amplified_variation)

print("Vertical thickness:", THICKNESS)
print("Lowest bottom Z:", z_min - THICKNESS)
print("Solid volume:", volume, "m3")

print("=" * 50)
