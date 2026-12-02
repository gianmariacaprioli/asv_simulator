
import os
import json

from qgis.core import (
    QgsProject,
    QgsGeometry,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform
)

OUTPUT_DIR = os.path.expanduser("~/vessel_bathymetry")

# ==========================================
# LOAD COMMON ORIGIN
# ==========================================

with open(os.path.join(OUTPUT_DIR, "viana_origin.txt")) as f:
    lines = f.readlines()

x0 = float(lines[1].split("=")[1])
y0 = float(lines[2].split("=")[1])

# ==========================================
# LOAD BORDER LAYER
# ==========================================

layers = [
    layer
    for layer in QgsProject.instance().mapLayers().values()
    if layer.name().startswith("simulation_border")
]

if not layers:
    raise RuntimeError("Border layer not found")

layer = layers[0]

target_crs = QgsCoordinateReferenceSystem("EPSG:32629")

transform = QgsCoordinateTransform(
    layer.crs(),
    target_crs,
    QgsProject.instance()
)

geometries = []

for feature in layer.getFeatures():

    geom = QgsGeometry(feature.geometry())

    geom.transform(transform)

    if not geom.isGeosValid():
        geom = geom.makeValid()

    geometries.append(geom)

geometry = QgsGeometry.unaryUnion(geometries)

# ==========================================
# EXPORT LOCAL POLYGON COORDINATES
# ==========================================

if geometry.isMultipart():
    polygons = geometry.asMultiPolygon()
else:
    polygons = [geometry.asPolygon()]

output = []

for polygon in polygons:

    rings = []

    for ring in polygon:

        points = [
            [p.x() - x0, p.y() - y0]
            for p in ring
        ]

        if points and points[0] == points[-1]:
            points.pop()

        rings.append(points)

    output.append(rings)

path = os.path.join(OUTPUT_DIR, "viana_border.json")

with open(path, "w") as f:
    json.dump(output, f, indent=2)

print("Border exported successfully")
print("Polygons:", len(output))
print("Common origin:", x0, y0)
print("Output:", path)
