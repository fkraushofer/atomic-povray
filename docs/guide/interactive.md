# Interactive rendering in Jupyter

Install the `notebook` extra (`python -m pip install ".[notebook]"`) to use
{func}`~atomic_povray.interactive_render`. A session displays only the
requested controls and renders low-quality, headless previews in the
background. If settings change while POV-Ray is busy, the newest pending state
is rendered next rather than starting overlapping renders:

```python
from atomic_povray import Control, interactive_render

session = interactive_render(
    scene,
    "structure.png",
    RenderConfig(quality=9, display=False),
    controls=[
        "camera.direction",
        "camera.target",
        Control("camera.width", min=10, max=40, step=0.1),
        "scene.light.location",
    ],
)
```

Controls are addressed by dotted names. Use
{func}`~atomic_povray.available_controls` to list all supported leaf-control
names in alphabetical order, and {class}`~atomic_povray.Control` to override a
single control's range or step.

## Lights

`scene.light.location`, `scene.light.color`, and `scene.light.intensity`
control the first light. Area lights additionally support
`scene.light.angular_diameter`. Request the namespace `"scene.light"` to show
all controls applicable to that light. For scenes with several lights, address
each one by its zero-based position in `scene.lights`:

```python
controls=[
    "scene.lights[0]",
    "scene.lights[1]",
]
```

Each indexed namespace expands to `.location`, `.color`, `.intensity`, and, for
an `AreaLight`, `.angular_diameter`. Inapplicable namespace children are
omitted automatically; requesting an inapplicable leaf directly still raises an
error.

Ambient illumination has separate color and scalar intensity controls. The
intensity scales all RGB channels, supports overbright values above 1, and has
a default displayed range from 0 to 10:

```python
controls=["scene.ambient_light"]
```

This expands to `scene.ambient_light.color` and
`scene.ambient_light.intensity`.

## Preview and full-quality renders

The **Render full quality** button writes the requested output with the
supplied `RenderConfig`. Preview rendering defaults to at most 480 pixels wide,
quality 3, no antialiasing, and no radiosity. Pass `quality=` to override only
the preview quality while retaining all other reduced preview defaults:

```python
render_config = RenderConfig(quality=9, display=True)

session = interactive_render(
    scene,
    "structure.png",
    render_config,
    quality=9,
    controls=["camera.direction", "camera.width"],
)
```

`preview_config` remains available when other preview settings also need to be
customized. It is used as-is except that `display` is always forced to `False`,
keeping preview renders headless. If both are supplied, `quality=` overrides
the quality in `preview_config`.

Previews start shortly after a control changes. `debounce_s` (default 0.12 s)
is the pause before a queued preview starts, and `max_wait_s` (default 0.3 s)
caps how long continuous slider movement can postpone it. `display_width`
(default 480 pixels) sets the displayed image width.

## Camera controls

The interactive `camera.width` control applies to either projection. Request
`"camera"` to expose all camera controls while retaining width-based framing.
That namespace omits `camera.angle` and its **Override angle** checkbox unless
the camera already has an explicit angle. Request `camera.angle` directly when
an explicit field-of-view override is wanted; the checkbox is then added
automatically. While it is cleared, the displayed angle follows width and
camera distance automatically.

## Style controls

Style and depth-shading controls additionally require the original geometry and
style configuration, because those values cannot be recovered from a finished
scene:

```python
session = interactive_render(
    scene,
    "structure.png",
    RenderConfig(quality=9, display=False),
    geometry=geometry,
    style_config=style_config,
    controls=[
        "style.atom_size_scale",
        "style.depth_shading.origin",
        "style.depth_shading.decay_length",
    ],
)
```

These controls re-run `apply_styles()` against the existing geometry without
repeating bond discovery. Requesting any depth-shading field automatically
includes its enable/disable control, and values are retained while depth
shading or fog is disabled. Pass the original `extra_primitives=` when they
must remain in a restyled scene.

## Namespaces

Namespace strings can expose every applicable registered child, for example
`"style.default_atom_finish"`, `"style.default_bond_finish"`,
`"style.default_polyhedron_finish"`, `"style.depth_shading"`, or
`"scene.fog"`. Finish namespaces include `ambient`, `diffuse`, `emission`,
`phong`, `phong_size`, and `specular`. Duplicate leaves are removed while
preserving their first occurrence. A custom `Control(...)` remains leaf-only,
because one range override cannot be applied meaningfully to heterogeneous
children.

## Driving a session from code

The widgets are optional conveniences. `session.set_value("camera.width", 25)`
changes any registered control, visible or not, and queues a preview;
`session.render_full()` does the same as the **Render full quality** button
and keeps the `.pov` and `.ini` files beside the output; `await
session.cancel()` drops pending requests and stops a running POV-Ray process.
These methods need a running asyncio event loop, as in a notebook.

## Keeping the result

{meth}`session.set_controls(...) <atomic_povray.InteractiveRenderSession.set_controls>`
can replace the visible controls without losing earlier changes.
`session.values` contains all accumulated differences from the initial scene
and style configuration, and
{meth}`session.as_python() <atomic_povray.InteractiveRenderSession.as_python>`
returns a copyable {func}`~atomic_povray.apply_interactive_values` snippet
using the variable names `scene` and `style_config`. Paste it into a script to
reproduce the interactively chosen settings.
