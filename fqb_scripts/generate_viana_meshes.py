
import bpy
import bmesh
import os
import json

from collections import Counter
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

# ==========================================
# PARAMETERS
# ==========================================

INPUT_DIR = os.path.expanduser("~/vessel_bathymetry")

XYZ_FILE = os.path.join(INPUT_DIR, "viana_seabed.xyz")
BORDER_FILE = os.path.join(INPUT_DIR, "viana_border.json")

BASE_Z = -7.0
BORDER_TOP_Z = 1.5

# ==========================================
# CHECK INPUT FILES
# ==========================================

for path in (XYZ_FILE, BORDER_FILE):
    if not os.path.isfile(path):
        raise FileNotFoundError(path)

# ==========================================
# HELPER: CREATE MESH OBJECT
# ==========================================

def create_object(name, vertices, faces, color):

    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    # Recalculate normals
    bm = bmesh.new()
    bm.from_mesh(mesh)

    bmesh.ops.recalc_face_normals(
        bm, faces=list(bm.faces)
    )

    non_manifold = sum(
        not edge.is_manifold for edge in bm.edges
    )

    bm.to_mesh(mesh)
    bm.free()

    # Material
    mat = bpy.data.materials.new(name + "_material")
    mat.diffuse_color = color

    obj.data.materials.append(mat)
    obj.color = color

    print(
        name,
        "Vertices:", len(mesh.vertices),
        "Faces:", len(mesh.polygons),
        "Non-manifold edges:", non_manifold
    )

    return obj


# ==========================================
# HELPER: CLOSE SURFACE AT BASE_Z
# ==========================================

def close_surface(vertices, top_faces, base_z):

    n = len(vertices)

    bottom_vertices = [
        (x, y, base_z)
        for x, y, z in vertices
    ]

    all_vertices = vertices + bottom_vertices

    faces = list(top_faces)

    # Bottom surface
    for face in top_faces:
        faces.append(
            tuple(i + n for i in reversed(face))
        )

    # Identify boundary edges
    edge_count = Counter()
    edge_direction = {}

    for face in top_faces:

        for k in range(len(face)):

            a = face[k]
            b = face[(k + 1) % len(face)]

            key = tuple(sorted((a, b)))

            edge_count[key] += 1
            edge_direction[key] = (a, b)

    # Vertical walls
    for edge, count in edge_count.items():

        if count == 1:

            a, b = edge_direction[edge]

            faces.append(
                (b, a, a + n, b + n)
            )

    return all_vertices, faces


# ==========================================
# LOAD SEABED XYZ
# ==========================================

points = []

with open(XYZ_FILE, "r") as f:

    for line in f:

        if not line.strip():
            continue

        x, y, z = map(float, line.split())

        points.append((x, y, z))

if not points:
    raise RuntimeError("Empty viana_seabed.xyz")

if BASE_Z >= min(p[2] for p in points):
    raise RuntimeError("BASE_Z must be below seabed")

# Detect grid resolution
xs = sorted(set(p[0] for p in points))
ys = sorted(set(p[1] for p in points))

dx = min(
    b - a for a, b in zip(xs, xs[1:])
    if b - a > 0.0001
)

dy = min(
    b - a for a, b in zip(ys, ys[1:])
    if b - a > 0.0001
)

xmin = xs[0]
ymin = ys[0]

print("Grid resolution:", dx, dy)
print("XYZ points:", len(points))

# ==========================================
# RECONSTRUCT SEABED SURFACE
# ==========================================

grid = {}

for index, (x, y, z) in enumerate(points):

    i = round((x - xmin) / dx)
    j = round((y - ymin) / dy)

    grid[(i, j)] = index

top_faces = []

for i, j in grid:

    corners = [
        grid.get((i, j)),
        grid.get((i + 1, j)),
        grid.get((i + 1, j + 1)),
        grid.get((i, j + 1))
    ]

    available = [
        index for index in corners
        if index is not None
    ]

    if len(available) == 4:

        a, b, c, d = available

        top_faces.append((a, b, c))
        top_faces.append((a, c, d))

    elif len(available) == 3:

        top_faces.append(tuple(available))

if not top_faces:
    raise RuntimeError("No seabed faces generated")

# Remove unused vertices
used = sorted({
    i for face in top_faces for i in face
})

remap = {
    old: new for new, old in enumerate(used)
}

points = [points[i] for i in used]

top_faces = [
    tuple(remap[i] for i in face)
    for face in top_faces
]

# ==========================================
# EXTRUDE SEABED DOWN TO BASE_Z
# ==========================================

seabed_vertices, seabed_faces = close_surface(
    points,
    top_faces,
    BASE_Z
)

# ==========================================
# LOAD BORDER POLYGONS
# ==========================================

with open(BORDER_FILE, "r") as f:
    polygons = json.load(f)


def inside_ring(point, ring):

    x, y = point
    inside = False

    for i in range(len(ring)):

        ax, ay = ring[i]
        bx, by = ring[(i + 1) % len(ring)]

        if (ay > y) != (by > y):

            cross_x = (
                ax + (y - ay)
                * (bx - ax) / (by - ay)
            )

            if x < cross_x:
                inside = not inside

    return inside


# ==========================================
# TRIANGULATE AND EXTRUDE BORDER
# ==========================================

border_vertices = []
border_faces = []

for polygon in polygons:

    coords = []
    edges = []
    rings = []

    for ring in polygon:

        clean = []

        for p in ring:

            if not clean or p != clean[-1]:
                clean.append(p)

        if clean and clean[0] == clean[-1]:
            clean.pop()

        if len(clean) < 3:
            continue

        rings.append(clean)

        start = len(coords)

        coords.extend(
            Vector((x, y)) for x, y in clean
        )

        for i in range(len(clean)):

            edges.append((
                start + i,
                start + (i + 1) % len(clean)
            ))

    if not rings:
        continue

    # Constrained Delaunay triangulation
    result = delaunay_2d_cdt(
        coords,
        edges,
        [],
        0,
        0.00001
    )

    out_verts = result[0]
    out_faces = result[2]

    surface_faces = []

    for face in out_faces:

        if len(face) != 3:
            continue

        cx = sum(out_verts[i].x for i in face) / 3
        cy = sum(out_verts[i].y for i in face) / 3

        # Keep only triangles inside the polygon
        if not inside_ring((cx, cy), rings[0]):
            continue

        # Preserve internal holes
        if any(
            inside_ring((cx, cy), hole)
            for hole in rings[1:]
        ):
            continue

        a, b, c = face

        ab = out_verts[b] - out_verts[a]
        ac = out_verts[c] - out_verts[a]

        if ab.x * ac.y - ab.y * ac.x < 0:
            face = (a, c, b)

        surface_faces.append(tuple(face))

    if not surface_faces:
        raise RuntimeError("Empty border polygon")

    used = sorted({
        i for face in surface_faces for i in face
    })

    remap = {
        old: new for new, old in enumerate(used)
    }

    surface_vertices = [
        (
            out_verts[i].x,
            out_verts[i].y,
            BORDER_TOP_Z
        )
        for i in used
    ]

    surface_faces = [
        tuple(remap[i] for i in face)
        for face in surface_faces
    ]

    vertices, faces = close_surface(
        surface_vertices,
        surface_faces,
        BASE_Z
    )

    offset = len(border_vertices)

    border_vertices.extend(vertices)

    border_faces.extend(
        tuple(i + offset for i in face)
        for face in faces
    )

if not border_faces:
    raise RuntimeError("No border faces generated")

# ==========================================
# REMOVE DEFAULT / PREVIOUS OBJECTS
# ==========================================

for name in (
    "Cube",
    "Camera",
    "Light",
    "seabed",
    "border"
):

    obj = bpy.data.objects.get(name)

    if obj:
        bpy.data.objects.remove(
            obj, do_unlink=True
        )

# ==========================================
# CREATE FINAL OBJECTS
# ==========================================

seabed = create_object(
    "seabed",
    seabed_vertices,
    seabed_faces,
    (0.55, 0.42, 0.25, 1.0)
)

border = create_object(
    "border",
    border_vertices,
    border_faces,
    (0.45, 0.48, 0.50, 1.0)
)

# ==========================================
# SCENE UNITS
# ==========================================

scene = bpy.context.scene

scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

# ==========================================
# SELECT BOTH OBJECTS
# ==========================================

bpy.ops.object.select_all(action="DESELECT")

seabed.select_set(True)
border.select_set(True)

bpy.context.view_layer.objects.active = seabed

# ==========================================
# VIEWPORT SETTINGS
# ==========================================

for screen in bpy.data.screens:

    for area in screen.areas:

        if area.type == "VIEW_3D":

            area.spaces.active.clip_end = 10000
            area.spaces.active.shading.color_type = (
                "MATERIAL"
            )

print("================================")
print("MESH GENERATION COMPLETED")
print("Seabed dimensions:", tuple(seabed.dimensions))
print("Border dimensions:", tuple(border.dimensions))
print("================================")
