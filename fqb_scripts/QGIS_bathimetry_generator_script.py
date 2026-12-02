from qgis.core import QgsWkbTypes
import os
import math
import numpy as np

from osgeo import gdal, osr
from qgis.core import (
    QgsProject,
    QgsGeometry,
    QgsPointXY,
    QgsRasterLayer
)

# ==========================================
# PARAMETERS
# ==========================================

LAYER_NAME = "simulation_area"

OUTPUT_DIR = os.path.expanduser("~/vessel_bathymetry")

RESOLUTION = 1.0

MIN_DEPTH = 3.0
MAX_DEPTH = 5.5

NODATA = -9999.0

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ==========================================
# LOAD POLYGON
# ==========================================

layers = QgsProject.instance().mapLayersByName(
    LAYER_NAME
)

if not layers:
    raise RuntimeError("Layer not found")

layer = layers[0]

if layer.crs().authid() != "EPSG:32629":
    raise RuntimeError(
        "The layer must use EPSG:32629"
    )

geometries = [
    f.geometry()
    for f in layer.getFeatures()
    if not f.geometry().isEmpty()
]

geometry = QgsGeometry.unaryUnion(geometries)

if geometry.isEmpty():
    raise RuntimeError("Empty geometry")

if not geometry.isGeosValid():
    geometry = geometry.makeValid()

boundary = geometry.convertToType(
    QgsWkbTypes.LineGeometry, True
)

# ==========================================
# GRID GENERATION
# ==========================================

bbox = geometry.boundingBox()

xmin = bbox.xMinimum()
xmax = bbox.xMaximum()
ymin = bbox.yMinimum()
ymax = bbox.yMaximum()

nx = math.ceil((xmax - xmin) / RESOLUTION)
ny = math.ceil((ymax - ymin) / RESOLUTION)

# Common local origin for Blender and Gazebo
x0 = (xmin + xmax) / 2
y0 = (ymin + ymax) / 2

distances = np.full(
    (ny, nx), NODATA, dtype=np.float32
)

engine = QgsGeometry.createGeometryEngine(
    geometry.constGet()
)
engine.prepareGeometry()

# ==========================================
# DISTANCE FROM BOUNDARY
# ==========================================

for row in range(ny):

    y = ymax - (row + 0.5) * RESOLUTION

    for col in range(nx):

        x = xmin + (col + 0.5) * RESOLUTION

        point = QgsGeometry.fromPointXY(
            QgsPointXY(x, y)
        )

        if engine.contains(point.constGet()):
            distances[row, col] = (
                boundary.distance(point)
            )

valid = distances != NODATA

if not np.any(valid):
    raise RuntimeError("No valid raster cells")

dmax = np.max(distances[valid])

if dmax <= 0:
    raise RuntimeError("Invalid distance range")

# ==========================================
# SYNTHETIC BATHYMETRY
# ==========================================

bathymetry = np.full(
    (ny, nx), NODATA, dtype=np.float32
)

r = distances[valid] / dmax

bathymetry[valid] = (
    -MIN_DEPTH
    - (MAX_DEPTH - MIN_DEPTH)
    * (3 * r**2 - 2 * r**3)
)

# ==========================================
# EXPORT GEOTIFF
# ==========================================

tif_path = os.path.join(
    OUTPUT_DIR,
    "viana_bathymetry.tif"
)

driver = gdal.GetDriverByName("GTiff")

dataset = driver.Create(
    tif_path,
    nx,
    ny,
    1,
    gdal.GDT_Float32
)

dataset.SetGeoTransform((
    xmin,
    RESOLUTION,
    0,
    ymax,
    0,
    -RESOLUTION
))

srs = osr.SpatialReference()
srs.ImportFromEPSG(32629)

dataset.SetProjection(srs.ExportToWkt())

band = dataset.GetRasterBand(1)
band.SetNoDataValue(NODATA)
band.WriteArray(bathymetry)
band.FlushCache()

band = None
dataset = None

# ==========================================
# EXPORT LOCAL XYZ
# ==========================================

xyz_path = os.path.join(
    OUTPUT_DIR,
    "viana_seabed.xyz"
)

with open(xyz_path, "w") as file:

    for row in range(ny):

        for col in range(nx):

            if not valid[row, col]:
                continue

            x = xmin + (col + 0.5) * RESOLUTION
            y = ymax - (row + 0.5) * RESOLUTION
            z = bathymetry[row, col]

            file.write(
                f"{x-x0:.4f} "
                f"{y-y0:.4f} "
                f"{z:.4f}\n"
            )

# ==========================================
# SAVE LOCAL ORIGIN
# ==========================================

with open(
    os.path.join(OUTPUT_DIR, "viana_origin.txt"),
    "w"
) as file:

    file.write(f"EPSG:32629\n")
    file.write(f"X0 = {x0}\n")
    file.write(f"Y0 = {y0}\n")

# ==========================================
# LOAD RASTER INTO QGIS
# ==========================================

raster = QgsRasterLayer(
    tif_path,
    "Synthetic Bathymetry"
)

QgsProject.instance().addMapLayer(raster)

print("Bathymetry generated successfully")
print("Grid:", nx, "x", ny)
print("Valid points:", np.count_nonzero(valid))
print("Minimum Z:", bathymetry[valid].min())
print("Maximum Z:", bathymetry[valid].max())
print("Local origin:", x0, y0)
print("Output directory:", OUTPUT_DIR)
