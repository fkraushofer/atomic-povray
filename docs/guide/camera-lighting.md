# Camera and lighting

{func}`~atomic_povray.make_scene` combines styled primitives, any
`extra_primitives`, a {class}`~atomic_povray.Camera`, lights, ambient light,
background, and fog into a {class}`~atomic_povray.Scene`. Changing anything on
this page only repeats `make_scene` and rendering; it never repeats styling or
the periodic bond search.

```python
scene = make_scene(
    styled.primitives,
    camera=camera,
    lights=(get_default_light(camera),),
    ambient_light=0.5,
    extra_primitives=labels,
)
```

## Camera

Create cameras with
{meth}`Camera.orthographic() <atomic_povray.Camera.orthographic>` or
{meth}`Camera.perspective() <atomic_povray.Camera.perspective>`:

```python
camera = Camera.orthographic(
    direction=(0, 100, 0),
    target=(0, 0, 0),
    up=(0, 0, 1),
    width=20,
)
```

### Direction and target

The camera `direction` points from the camera toward `target`; its magnitude
sets the camera distance. The emitted camera position is therefore
`target - direction`. Keeping `direction` fixed while changing `target`
translates the view without changing its orientation or perspective.

### Image orientation

The camera `up` vector is a world-space hint for the top of the image. Its
component parallel to `direction` is ignored, while its perpendicular component
points toward the rendered image's top edge. For example, a view along
`direction=(0, 0, -100)` with `up=(0, 1, 0)` places positive Cartesian y toward
the top of the image; reversing the view direction does not implicitly reverse
the requested up direction.

### Framing and projection

`width` sets the horizontal framing width in Å for both orthographic and
perspective cameras. The vertical extent follows from the image aspect ratio
(`RenderConfig.width` / `height`). For perspective cameras, atomic-povray
derives the field of view from that width and the camera-to-target distance,
so switching projection preserves the framing in the plane through the target:

```python
camera = Camera.perspective(
    direction=(0, 100, 0),
    target=(0, 0, 0),
    up=(0, 0, 1),
    width=20,
)
```

Pass `angle=` (in degrees) only when you want an explicit field-of-view
override; it then takes precedence over the width-derived angle.
{attr}`Camera.effective_angle <atomic_povray.Camera.effective_angle>` reports
the angle actually used.

## Lights

### The default light

{func}`get_default_light(camera) <atomic_povray.get_default_light>` creates a
soft {class}`~atomic_povray.AreaLight` that tracks the camera, offset half a
camera distance upward and half a camera distance to screen-right. This gives
the target consistent elevated three-quarter illumination while the view
changes. Its defaults are equivalent to
`AreaLight(intensity=1.8, angular_diameter=35.0, samples=(9, 9), adaptive=3)`;
all four settings can be overridden directly:

```python
light = get_default_light(camera, intensity=1.5, angular_diameter=20.0)
```

If no lights are passed to `make_scene`, the scene has no light sources and is
lit only by ambient light.

### Area lights

An {class}`~atomic_povray.AreaLight` is placed explicitly by `location` and
faces `target`:

```python
key = AreaLight(
    location=(30.0, -40.0, 60.0),
    target=(0.0, 0.0, 10.0),
    intensity=1.6,
    angular_diameter=35.0,
)
```

`angular_diameter` is the apparent size of the light source seen from
`target`, in degrees. Larger values give softer shadows; colocated lights with
different diameters therefore cast shadows of different softness. `samples`
and `adaptive` trade shadow smoothness against render time. By default the
emitting area is `circular` and `orient`ed toward each lit point, which avoids
square-looking shadow artifacts; set `jitter=True` to randomize sample
positions and reduce banding at the cost of slight noise.

### Point lights and several lights

A {class}`~atomic_povray.PointLight` gives hard shadows and renders faster.
`shadowless=True` makes it illuminate without casting shadows, which is useful
as a fill light. Scenes may contain any number of lights:

```python
scene = make_scene(
    styled.primitives,
    camera=camera,
    lights=(
        get_default_light(camera),
        PointLight(location=(-50.0, -50.0, 40.0), intensity=0.4, shadowless=True),
    ),
)
```

Every light has a `color` whose RGB channels are multiplied by `intensity`.

## Ambient light

Each material's `ambient` coefficient is multiplied by the scene-level
`ambient_light` in POV-Ray. Use the scalar shorthand for a neutral global
adjustment:

```python
scene = make_scene(
    styled.primitives,
    camera=camera,
    lights=(get_default_light(camera),),
    ambient_light=0.5,
)
```

This is equivalent to `Color(0.5, 0.5, 0.5)`. It applies consistently to every
primitive in the scene, including manually supplied `extra_primitives`. Values
above `1` are allowed for overbright ambient illumination. Change an individual
object's contribution with `Finish(ambient=...)` or `Material(ambient=...)`;
see [Finishes and materials](styling.md#finishes-and-materials).

## Radiosity

POV-Ray radiosity provides indirect illumination and can produce much more
natural-looking shadows and surfaces, but it is substantially slower. It is a
render setting and disabled by default. Enable the conservative
general-purpose {class}`~atomic_povray.Radiosity` preset with:

```python
from atomic_povray import Radiosity, RenderConfig

config = RenderConfig(radiosity=Radiosity())
```

The preset corresponds to `pretrace_start=0.08`, `pretrace_end=0.01`,
`count=100`, `error_bound=0.5`, and `recursion_limit=2`; pass different values
to `Radiosity` when tuning a final render. Radiosity supplies indirect
illumination, so disable POV-Ray's separate ambient illumination at scene
level:

```python
scene = make_scene(
    styled.primitives,
    camera=camera,
    lights=(get_default_light(camera),),
    ambient_light=0,
)
```

POV-Ray multiplies every material's `ambient` coefficient by this global value,
so `ambient_light=0` disables ambient illumination for all scene primitives,
including `extra_primitives`, without changing their finishes. When radiosity
is enabled with nonzero `ambient_light`, SDL generation emits a warning if any
scene primitive retains a nonzero material ambient coefficient, but continues
normally.
