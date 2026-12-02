
import os
import numpy as np

from osgeo import gdal

from qgis.core import (
    QgsProject,
    QgsRasterLayer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsPointXY
)

# ==========================================
# PARAMETERS
# ==========================================

LAYER_NAME = "F3_2024"

OUTPUT_DIR = os.path.expanduser("~/vessel_bathymetry")

CENTER_LAT = 41.686526
CENTER_LON = -9.057421

SIDE_LENGTH = 7000.0
RESOLUTION = 100.0

TARGET_CRS = "EPSG:32629"

NODATA = -9999.0

os.makedirs(OUTPUT_DIR, exist_ok=True)

gdal.UseExceptions()

# ==========================================
# LOAD EMODNET RASTER
# ==========================================

project = QgsProject.instance()

layers = project.mapLayersByName(LAYER_NAME)

if not layers:
    raise RuntimeError(
        "EMODnet raster layer not found"
    )

layer = layers[0]

source_path = layer.source()

source = gdal.Open(source_path)

if source is None:
    raise RuntimeError("Cannot open raster")

# ==========================================
# COMPUTE LOCAL ORIGIN
# ==========================================

transform = QgsCoordinateTransform(
    QgsCoordinateReferenceSystem("EPSG:4326"),
    QgsCoordinateReferenceSystem(TARGET_CRS),
    project
)

center = transform.transform(
    QgsPointXY(CENTER_LON, CENTER_LAT)
)

x0 = center.x()
y0 = center.y()

half = SIDE_LENGTH / 2

xmin = x0 - half
xmax = x0 + half

ymin = y0 - half
ymax = y0 + half

print("UTM origin:", x0, y0)

# ==========================================
# REPROJECT, CLIP AND RESAMPLE
# ==========================================

tif_path = os.path.join(
    OUTPUT_DIR,
    "windfloat_bathymetry.tif"
)

options = gdal.WarpOptions(
    format="GTiff",
    dstSRS=TARGET_CRS,
    outputBounds=(xmin, ymin, xmax, ymax),
    xRes=RESOLUTION,
    yRes=RESOLUTION,
    resampleAlg=gdal.GRA_Bilinear,
    outputType=gdal.GDT_Float32,
    dstNodata=NODATA,
    creationOptions=["COMPRESS=LZW"]
)

dataset = gdal.Warp(
    tif_path,
    source,
    options=options
)

if dataset is None:
    raise RuntimeError("GDAL Warp failed")

# ==========================================
# READ BATHYMETRY
# ==========================================

band = dataset.GetRasterBand(1)

bathymetry = band.ReadAsArray()

gt = dataset.GetGeoTransform()

ny, nx = bathymetry.shape

valid = (
    np.isfinite(bathymetry)
    & (bathymetry != NODATA)
)

missing = np.count_nonzero(~valid)

print("Grid:", nx, "x", ny)
print("Missing cells:", missing)

if not np.any(valid):
    raise RuntimeError("No bathymetric data")

print("Minimum Z:", bathymetry[valid].min())
print("Maximum Z:", bathymetry[valid].max())

if missing > 0:
    raise RuntimeError(
        "Missing bathymetric data. "
        "Check raster coverage before exporting."
    )

if np.any(bathymetry[valid] >= 0):
    raise RuntimeError(
        "Non-negative elevations detected. "
        "Check depth sign and raster coverage."
    )

# ==========================================
# EXPORT LOCAL XYZ
# ==========================================

xyz_path = os.path.join(
    OUTPUT_DIR,
    "windfloat_seabed.xyz"
)

with open(xyz_path, "w") as f:

    for row in range(ny):

        for col in range(nx):

            x = (
                gt[0]
                + (col + 0.5) * gt[1]
                + (row + 0.5) * gt[2]
            )

            y = (
                gt[3]
                + (col + 0.5) * gt[4]
                + (row + 0.5) * gt[5]
            )

            z = bathymetry[row, col]

            f.write(
                f"{x-x0:.4f} "
                f"{y-y0:.4f} "
                f"{z:.4f}\n"
            )

# ==========================================
# SAVE COMMON ORIGIN
# ==========================================

origin_path = os.path.join(
    OUTPUT_DIR,
    "windfloat_origin.txt"
)

with open(origin_path, "w") as f:

    f.write(f"{TARGET_CRS}\n")
    f.write(f"X0 = {x0}\n")
    f.write(f"Y0 = {y0}\n")
    f.write(f"Latitude = {CENTER_LAT}\n")
    f.write(f"Longitude = {CENTER_LON}\n")
    f.write(f"Resolution = {RESOLUTION}\n")
    f.write(f"Side length = {SIDE_LENGTH}\n")

band = None
dataset = None
source = None

# ==========================================
# ADD RESULT TO QGIS
# ==========================================

raster = QgsRasterLayer(
    tif_path,
    "WindFloat Atlantic Bathymetry"
)

project.addMapLayer(raster)

iface.setActiveLayer(raster)
iface.zoomToActiveLayer()

print("================================")
print("BATHYMETRY EXPORT COMPLETED")
print("Points:", nx * ny)
print("Output directory:", OUTPUT_DIR)
print("================================")
