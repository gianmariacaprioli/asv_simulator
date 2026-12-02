import FreeCAD as App
import csv
from pathlib import Path

doc = App.ActiveDocument
source = doc.getObject("Feature")

if source is None:
    raise RuntimeError("Feature originale non trovata")

parts = source.Shape.childShapes()

output = Path(
    "/home/jim/Desktop/AEROSUB/FreeCad_Scripts/"
    "vessel_dimensions.csv"
)

with open(str(output), "w") as f:
    writer = csv.writer(f)

    writer.writerow([
        "part", "type", "solids", "faces",
        "length_x_mm", "length_y_mm", "length_z_mm",
        "center_x_mm", "center_y_mm", "center_z_mm",
        "xmin_mm", "xmax_mm",
        "ymin_mm", "ymax_mm",
        "zmin_mm", "zmax_mm"
    ])

    for i, part in enumerate(parts):

        bb = part.BoundBox

        cx = (bb.XMin + bb.XMax) / 2.0
        cy = (bb.YMin + bb.YMax) / 2.0
        cz = (bb.ZMin + bb.ZMax) / 2.0

        writer.writerow([
            i,
            part.ShapeType,
            len(part.Solids),
            len(part.Faces),
            round(bb.XLength, 2),
            round(bb.YLength, 2),
            round(bb.ZLength, 2),
            round(cx, 2),
            round(cy, 2),
            round(cz, 2),
            round(bb.XMin, 2),
            round(bb.XMax, 2),
            round(bb.YMin, 2),
            round(bb.YMax, 2),
            round(bb.ZMin, 2),
            round(bb.ZMax, 2)
        ])

        print(
            "Part {:02d} | {:9s} | "
            "{:.0f} x {:.0f} x {:.0f} mm | "
            "Center ({:.0f}, {:.0f}, {:.0f})".format(
                i,
                part.ShapeType,
                bb.XLength,
                bb.YLength,
                bb.ZLength,
                cx, cy, cz
            )
        )

print("\nCSV salvato in:", output)