import FreeCAD as App
import Mesh
from pathlib import Path

doc = App.ActiveDocument

if doc is None:
    raise RuntimeError("Nessun documento aperto")

OUTPUT = Path(
    "/home/jim/Desktop/AEROSUB/FreeCad_Scripts/exports"
)
OUTPUT.mkdir(parents=True, exist_ok=True)

# Vascello completo senza eliche
vessel = doc.getObject("Vessel_No_Propellers")

if vessel is None:
    raise RuntimeError("Vessel_No_Propellers non trovato")

vessel_parts = [
    obj for obj in vessel.Group
    if hasattr(obj, "Shape") and not obj.Shape.isNull()
]

if not vessel_parts:
    raise RuntimeError("Il gruppo del vascello è vuoto")

# Eliche identificate precedentemente
propellers = {
    "propeller_left.stl": "Motor_30_Solid_05",
    "propeller_right.stl": "Motor_33_Solid_05",
}

# Esportazione del vascello
Mesh.export(
    vessel_parts,
    str(OUTPUT / "vessel_hull.stl")
)

print("Vascello esportato")

# Esportazione delle eliche
for filename, object_name in propellers.items():

    obj = doc.getObject(object_name)

    if obj is None:
        raise RuntimeError(
            "Oggetto non trovato: " + object_name
        )

    Mesh.export(
        [obj],
        str(OUTPUT / filename)
    )

    print("Esportato:", filename)

print("\nEsportazione completata:")
print(OUTPUT)