import FreeCAD as App
import FreeCADGui as Gui
import Part

doc = App.ActiveDocument
source = doc.getObject("Feature")

if source is None:
    raise RuntimeError("Feature originale non trovato")

hull = source.Shape.childShapes()[26]

# Conta quante facce condividono ciascun bordo
free_edges = []

for edge in hull.Edges:

    adjacent_faces = 0

    for face in hull.Faces:
        if any(edge.isSame(fe) for fe in face.Edges):
            adjacent_faces += 1

    if adjacent_faces == 1:
        free_edges.append(edge)

print("Facce della Shell:", len(hull.Faces))
print("Bordi liberi:", len(free_edges))

if free_edges:

    obj = doc.getObject("Hull_Open_Edges")

    if obj is None:
        obj = doc.addObject(
            "PartDesign::Feature",
            "Hull_Open_Edges"
        )

    obj.Shape = Part.makeCompound(free_edges)

    obj.ViewObject.LineColor = (1.0, 0.0, 0.0)
    obj.ViewObject.LineWidth = 4.0
    obj.ViewObject.DisplayMode = "Wireframe"

    obj.Visibility = True

    # Visualizza lo scafo originale per confronto
    shell_obj = doc.getObject("Shell_26")

    if shell_obj:
        shell_obj.Visibility = True
        shell_obj.ViewObject.Transparency = 65

    doc.recompute()

    Gui.activeDocument().activeView().fitAll()

print("Analisi completata.")