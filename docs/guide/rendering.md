# Scenes and rendering

{func}`~atomic_povray.make_scene` combines styled primitives, any
`extra_primitives`, a {class}`~atomic_povray.Camera`, lights, background, and
fog into a {class}`~atomic_povray.Scene`. The POV-Ray backend then serializes
that scene to SDL and, optionally, renders it. Changing the camera only repeats
`make_scene` and `render_scene`; changing colors or radii repeats
`apply_styles` onward. Neither operation repeats periodic bond detection.

## Camera and lighting

### Camera

Create cameras with {meth}`Camera.orthographic() <atomic_povray.Camera.orthographic>`
or {meth}`Camera.perspective() <atomic_povray.Camera.perspective>`:

```python
camera = Camera.orthographic(
    direction=(0, 100, 0),
    target=(0, 0, 0),
    up=(0, 0, 1),
    width=20,
)
```

The camera `direction` points from the camera toward `target`; its magnitude
sets the camera distance. The emitted camera position is therefore
`target - direction`. Keeping `direction` fixed while changing `target`
translates the view without changing its orientation or perspective.

The camera `up` vector is a world-space hint for the top of the image. Its
component parallel to `direction` is ignored, while its perpendicular component
points toward the rendered image's top edge. For example, a view along
`direction=(0, 0, -100)` with `up=(0, 1, 0)` places positive Cartesian y toward
the top of the image; reversing the view direction does not implicitly reverse
the requested up direction.

`width` sets the horizontal framing width for both orthographic and perspective
cameras. For perspective cameras, atomic-povray derives the field of view from
that width and the camera-to-target distance, so switching projection preserves
the framing in the plane through the target. Pass `angle=` to
`Camera.perspective()` only when you want an explicit field-of-view override.

### Lights

{func}`get_default_light(camera) <atomic_povray.get_default_light>` creates a
soft {class}`~atomic_povray.AreaLight` that tracks the camera, offset half a
camera distance upward and half a camera distance to screen-right. This gives
the target consistent elevated three-quarter illumination while the view
changes. Its defaults are equivalent to
`AreaLight(intensity=1.8, angular_diameter=35.0, samples=(9, 9), adaptive=3)`;
all four settings can be overridden directly.

Scenes may contain several lights, including {class}`~atomic_povray.PointLight`
objects. An area light's `angular_diameter` is the apparent source size seen
from its target, so colocated lights with different diameters give different
shadow softness.

### Ambient light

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
object's contribution with `Finish(ambient=...)` or `Material(ambient=...)`.

## Background and fog

POV-Ray's native constant {class}`~atomic_povray.Fog` is available as a
continuous alternative to
[directional depth shading](styling.md#depth-shading) when depth follows the
camera view:

```python
scene = make_scene(
    styled.primitives,
    camera=camera,
    background=Background(Color.from_hex("#F2F2F2")),
    fog=Fog(
        distance=30.0,
        color=Color.from_hex("#F2F2F2"),
    ),
)
```

Native fog blends every pixel according to the distance traveled from the
camera, so it varies continuously across primitives. It has no independent
Cartesian onset or shading direction; use directional depth shading when those
controls matter. Matching the fog and background colors gives the usual
atmospheric fade.

:::{warning}
POV-Ray evaluates fog only at render quality 9 or higher. A lower setting such
as `RenderConfig(quality=3)` is useful for fast camera and lighting previews,
but these previews omit fog. The package-wide default quality is `5`, which
also omits fog. `render_scene` emits a warning when a foggy scene is rendered
below quality 9.
:::

## Rendering and file output

Two workflows are supported:

- **Direct rendering** with {func}`~atomic_povray.render_scene`, which needs
  POV-Ray.
- **Standalone export** of a `.pov` scene and a matching `.ini` render file with
  {func}`~atomic_povray.write_scene` and {func}`~atomic_povray.write_ini`, which
  only need Python.

### Direct rendering

`render_scene` writes a `.pov` scene and `.ini` render file beside the
requested image and runs POV-Ray in that directory, so the output may be placed
in a relative or absolute subdirectory. Pass `cleanup=True` to remove the
generated `.pov` and `.ini` files after a successful render; both files are
retained when rendering fails so that the error can be diagnosed:

```python
result = render_scene(
    scene,
    "output/Rh+H2O_side.png",
    config,
    cleanup=True,
)
```

All render settings live in {class}`~atomic_povray.RenderConfig`: image size,
quality, antialiasing, output gamma, executable, SDL version, and more. Render
quality defaults to `5`.

Generated scenes explicitly include `global_settings { assumed_gamma 1.0 }`.
The generated SDL and `RenderConfig` default to POV-Ray 3.7. Use
`povray_version="3.8"` only when 3.8-specific SDL compatibility is needed.

### Standalone `.pov` and `.ini` export

To export both files for opening or rendering manually in POV-Ray:

```python
config = RenderConfig(width=1200, height=900, quality=5)
scene_path = write_scene(
    scene,
    "hematite.pov",
    width=config.width,
    height=config.height,
    povray_version=config.povray_version,
)
ini_path = write_ini(scene_path, "hematite.png", config)
```

:::{important}
Open or render `hematite.ini`, rather than the `.pov` file alone, to retain the
configured output gamma, antialiasing, transparency, quality, and size. Opening
only the `.pov` file does not reproduce the INI render settings.

POV-Ray transparency and refraction require quality 9 or higher. When using the
POV-Ray editor, also check its command-line or extra render options: an option
such as `+Q5` overrides the quality from the generated INI and makes
transparent polyhedra render opaque.
:::

{func}`~atomic_povray.scene_to_sdl` returns the SDL text directly, without
writing a file.

### Ray-tracing depth

Transparent or multiply reflected scenes can look slightly better with a larger
POV-Ray ray-depth limit, especially where several closed polyhedra overlap. This
is an optional quality refinement rather than a prerequisite for ordinary
transparency. Configure it directly rather than editing the generated scene:

```python
config = RenderConfig(max_trace_level=20)
```

### Radiosity

POV-Ray radiosity provides indirect illumination and can produce much more
natural-looking shadows and surfaces, but it is substantially slower. It is
disabled by default. Enable the conservative general-purpose
{class}`~atomic_povray.Radiosity` preset with:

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

### Raw POV-Ray additions

For advanced POV-Ray features not yet represented by the Python API,
`RenderConfig` also accepts raw `additional_pov` and `additional_ini` text. The
former is inserted after `global_settings` and before the generated camera; the
latter is appended to the generated INI file. These are deliberately raw escape
hatches, so their syntax is passed to POV-Ray without validation.

See {ref}`configure-the-pov-ray-executable` for Linux, Conda, and Windows
executable examples.
