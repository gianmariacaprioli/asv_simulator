# A36 Ocean Infinity

The source STL measures 35.99 × 9.20 m and uses metres. The SDF uses it
for both collision and rendering. The ship is static for deck operations,
with the provisional waterline at model Z = 0 and the hull bottom at
Z = −2.81 m.

The open aft deck is about 0.44 m above the water at model (−10, 0).
Example X500 spawn positions, allowing the skids to settle onto the deck:

| World | X (m) | Y (m) | Z (m) |
| --- | ---: | ---: | ---: |
| `viana_port` | −10 | 40 | 0.65 |
| `ocean_world` | −10 | 70 | 0.65 |

Gazebo and ROS 2 expose the WGS84 position at
`/a36_ocean_infinity/gps/fix`, using each world's geodetic origin.
The sensor is 2.4 m above the vessel's model origin.
