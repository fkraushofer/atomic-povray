# Background, fog, and depth shading

Depth cues make distant parts of a structure recede, which helps when a slab
or bulk crystal is viewed along a lattice direction. atomic-povray offers two
complementary mechanisms, both of which usually fade toward the background
color:

| | {ref}`Depth shading <depth-shading>` | {ref}`Fog <fog>` |
| --- | --- | --- |
| Configured in | `StyleConfig(depth_shading=...)` | `make_scene(fog=...)` |
| Applied | per primitive, while styling | per pixel, by POV-Ray |
| Depth measured | along any Cartesian direction, from an onset plane | from the camera |
| Visible at quality < 9 | yes | no |
| Varies across one atom | no, one color per primitive | yes, continuously |

Use depth shading when the fade should follow a structural direction (for
example "deeper below the surface") and start at a chosen plane. Use fog when
the fade should follow the line of sight.

## Background

The scene background is white by default. Pass a
{class}`~atomic_povray.Background` to `make_scene` to change it:

```python
scene = make_scene(
    styled.primitives,
    camera=camera,
    background=Background(Color.from_hex("#F2F2F2")),
)
```

For a PNG with a transparent background, combine a fully transparent
background color with an alpha channel in the output:

```python
scene = make_scene(
    styled.primitives,
    camera=camera,
    background=Background(Color(1.0, 1.0, 1.0, alpha=0.0)),
)
render_scene(scene, "structure.png", RenderConfig(transparent=True))
```

(depth-shading)=
## Depth shading

Directional {class}`~atomic_povray.DepthShading` is part of the style
configuration and is resolved into primitive colors during
{func}`~atomic_povray.apply_styles`:

```python
style_config = StyleConfig(
    ...,
    depth_shading=DepthShading(
        origin=(0.0, 0.0, 24.0),
        direction=(0.0, 0.0, -1.0),
        decay_length=30.0,
        target=Color(1.0, 1.0, 1.0),
    ),
)
```

The origin defines the onset plane perpendicular to `direction`. Colors before
that plane are unchanged. Beyond it, the original color contribution decays
exponentially and is `1/e` after `decay_length` (in Å). Spheres use their
centers, cylinders their midpoints, and meshes their optional
`reference_position` or otherwise the mean of their vertices. Coordination
polyhedra set this reference to their central atom. Set `target` to the
background color so that distant primitives fade into it.

To reproduce the fog-like appearance of the legacy renderer, diffuse and Phong
lighting decay as the square of the color factor, specular highlights decay as
its cube, and ambient lighting rises toward `1` so distant primitives flatten
into the target color. Filter and transmission are preserved by default. Set
`shade_alpha=True` to blend both transparency components toward the target:

```python
DepthShading(
    ...,
    target=Color(1.0, 1.0, 1.0, alpha=0.0),
    shade_alpha=True,
)
```

Because depth shading changes primitive colors rather than the scene, changing
it repeats `apply_styles` but not geometry construction.

(fog)=
## Fog

POV-Ray's native constant {class}`~atomic_povray.Fog` is a scene setting:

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
Cartesian onset or shading direction; use depth shading when those controls
matter. Matching the fog and background colors gives the usual atmospheric
fade.

:::{warning}
POV-Ray evaluates fog only at render quality 9 or higher. A lower setting such
as `RenderConfig(quality=3)` is useful for fast camera and lighting previews,
but these previews omit fog. The package-wide default quality is `5`, which
also omits fog. `render_scene` emits a warning when a foggy scene is rendered
below quality 9.
:::
