# Nautilus vessel model

The SDF and URDF use X forward, Y port and Z up. The assembled STL uses
millimetres. Both descriptions scale it by 0.001, rotate it by 1.094045 rad
about Z to align the motor shafts with the longitudinal axis, and offset it
by (-0.404, 0, -0.470) m. These offsets position the hull and propeller shafts in the model frame.

The assembled STL contains both motor housings. The separate propeller
meshes attach to the two rotating links at the estimated aft shaft exits,
(-1.530, +/-0.345, -0.3355) m in the body frame. Each mesh is rotated by
90 degrees about Z to align its CAD shaft axis with the joint's X axis.

## Flotation and inertia

The model uses one central box and the world’s standard Gazebo buoyancy
system, as does `tug_boat`. The 260 kg total mass and seawater density
of 1025 kg/m³ require roughly 0.254 m³ of water displacement. Integrating
the convex outlines of horizontal sections of the assembled STL, with the
aft drive units excluded at body X < −1.42 m, puts that displacement at
body Z ≈ −0.079 m. The section there is about 1.29 m wide and covers
2.66 m². The convex outlines approximate the outer hull envelope.

The 2.70 × 0.985 × 0.205 m box uses that waterplane area with an
effective rectangular width. Its bottom at body Z = −0.175 m gives
the same upright waterline at the nominal mass. Its top at body
Z = +0.030 m represents the aft landing surface. With seawater at
1025 kg/m³ and air at 1.225 kg/m³, the upright box displaces 0.25331 m³
of water and the model origin sits 0.07975 m above the water. Draft to
the main STL hull bottom at body Z ≈ −0.219 m is about 0.14 m.

The estimated diagonal dry inertia is (27, 140, 164) kg·m² in roll,
pitch and yaw. The longitudinal and transverse variances of a uniform
mass distributed over the CAD waterplane outline are 0.533 and 0.099 m².
The roll and pitch estimates include a vertical variance of 0.005 m²
from a nominal 0.245 m mass-distribution thickness. The tensor assumes
symmetry about the principal axes and excludes hydrodynamic added mass.

Gazebo 8.15 slices the box along its local Z axis when it tilts. The
effective center of mass at X = +0.1057 m and Z = −0.300 m sets the
low ballast and forward trim used with the standard buoyancy system.
This vertical coordinate is below the main hull keel and is a simulator
calibration. The dry inertia remains the estimate derived from the CAD
waterplane.

The hydrodynamics model represents surge drag as acting at effective
body Z = −0.17 m, within the immersed hull. The pitch derivatives
`mU = 17` and `mUabsU = 9.35` follow from multiplying the surge
derivatives by that vertical lever arm. This accounts for the pitch
moment of a drag force whose line of action is below the link origin.
The drag depth and mass properties are provisional.
