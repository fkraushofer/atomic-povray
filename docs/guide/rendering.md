# Rendering and output

The POV-Ray backend serializes a {class}`~atomic_povray.Scene` to POV-Ray SDL
and writes the render settings from a {class}`~atomic_povray.RenderConfig` to
an INI file. Two workflows are supported:

- **Direct rendering** with {func}`~atomic_povray.render_scene`, which needs a
  POV-Ray executable (see {ref}`configure-the-pov-ray-executable`).
- **Standalone export** of a `.pov` scene and a matching `.ini` render file
  with {func}`~atomic_povray.write_scene` and {func}`~atomic_povray.write_ini`,
  which only need Python.

Changing render settings never repeats geometry construction or styling.

## Direct rendering

`render_scene` writes a `.pov` scene and `.ini` render file beside the
requested image and runs POV-Ray in that directory, so the output may be placed
in a relative or absolute subdirectory. Pass `cleanup=True` to remove the
generated `.pov` and `.ini` files after a successful render; both files are
retained when rendering fails so that the error can be diagnosed:

```python
result = render_scene(
    scene,
    "output/Rh+H2O_side.png",
    RenderConfig(width=1200, height=900, quality=9),
    cleanup=True,
)
result.image_path
```

The returned {class}`~atomic_povray.RenderResult` records the image, scene,
and INI paths, the command line, and POV-Ray's captured output.

## Render settings

All render settings live in `RenderConfig`. The most commonly changed ones:

| Setting | Default | Meaning |
| --- | --- | --- |
| `width`, `height` | `800`, `600` | Image size in pixels; also sets the camera aspect ratio. |
| `quality` | `5` | POV-Ray quality 0–11; see [below](#choosing-a-render-quality). |
| `antialias` | `True` | Antialiasing; tune with `antialias_threshold` and `sampling_method`. |
| `transparent` | `False` | Write an alpha channel, for [transparent backgrounds](depth-cues.md#background). |
| `display` | `True` | Show POV-Ray's preview window while rendering. |
| `executable` | `"povray"` | POV-Ray command or full path. |
| `display_gamma`, `file_gamma` | POV-Ray default | Output gamma settings, independent of the scene's `assumed_gamma 1.0`. |
| `max_trace_level` | POV-Ray default | Ray-depth limit; see [below](#ray-tracing-depth). |
| `radiosity` | off | Indirect illumination; see [Radiosity](camera-lighting.md#radiosity). |
| `povray_version` | `"3.7"` | SDL `#version` of the generated scene. |

See the {class}`API reference <atomic_povray.RenderConfig>` for every
setting. Settings left unset come from the {doc}`profile <profiles>`; for the
optional settings (gamma, threshold, sampling method, trace level, radiosity,
and the raw additions), an explicit `None` switches the setting off even when
the profile enables it.

### Choosing a render quality

| Quality | Use |
| --- | --- |
| `3` | Fast previews of camera, lighting, and styling. No transparency or fog. |
| `5` (default) | Opaque figures with shadows. No transparency or fog. |
| `9` or higher | Final renders with transparent polyhedra, isosurfaces, or fog. |

POV-Ray only renders transparency, refraction, and fog at quality 9 or higher.
`render_scene` warns when a scene with fog is rendered below quality 9.

### Ray-tracing depth

Transparent or multiply reflected scenes can look slightly better with a larger
POV-Ray ray-depth limit, especially where several closed polyhedra overlap.
This is an optional quality refinement rather than a prerequisite for ordinary
transparency. Configure it directly rather than editing the generated scene:

```python
config = RenderConfig(max_trace_level=20)
```

### Raw POV-Ray additions

For advanced POV-Ray features not yet represented by the Python API,
`RenderConfig` also accepts raw `additional_pov` and `additional_ini` text. The
former is inserted after `global_settings` and before the generated camera;
the latter is appended to the generated INI file. These are deliberately raw
escape hatches, so their syntax is passed to POV-Ray without validation.

## Standalone `.pov` and `.ini` export

To export both files for opening or rendering manually in POV-Ray:

```python
config = RenderConfig(width=1200, height=900, quality=5)
scene_path = write_scene(
    scene,
    "hematite.pov",
    width=config.width,
    height=config.height,
    povray_version=config.povray_version,
    max_trace_level=config.max_trace_level,
    radiosity=config.radiosity,
    additional_pov=config.additional_pov,
)
ini_path = write_ini(scene_path, "hematite.png", config)
```

`write_scene` only writes the scene, so pass the scene-level settings
(`max_trace_level`, `radiosity`, `additional_pov`) from the same
`RenderConfig` explicitly; `write_ini` takes the rest from `config`.

:::{important}
Open or render `hematite.ini`, rather than the `.pov` file alone, to retain the
configured output gamma, antialiasing, transparency, quality, and size. Opening
only the `.pov` file does not reproduce the INI render settings.

When using the POV-Ray editor, also check its command-line or extra render
options: an option such as `+Q5` overrides the quality from the generated INI
and makes transparent polyhedra render opaque.
:::

{func}`~atomic_povray.scene_to_sdl` returns the SDL text directly, without
writing a file.

## SDL compatibility

Generated scenes explicitly include `global_settings { assumed_gamma 1.0 }`.
The generated SDL and `RenderConfig` default to POV-Ray 3.7. Use
`povray_version="3.8"` only when 3.8-specific SDL compatibility is needed.
SDL version, display gamma, file gamma, transparency, antialiasing, and render
quality are independent settings.
