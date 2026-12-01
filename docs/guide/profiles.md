# Reusable project profiles

{data}`~atomic_povray.DEFAULT_PROFILE` collects the shipped geometry, style,
scene, label, and render defaults in one immutable
{class}`~atomic_povray.AtomicPovrayProfile`. Build project profiles with
{func}`dataclasses.replace`; this avoids mutable global state and makes
notebook results independent of execution order:

```python
from dataclasses import replace
from atomic_povray import DEFAULT_PROFILE, Color, ElementOverride

MY_PROFILE = replace(
    DEFAULT_PROFILE,
    geometry=replace(DEFAULT_PROFILE.geometry, bond_scale=1.15),
    style=replace(
        DEFAULT_PROFILE.style,
        bond_radius=0.10,
        element_overrides={
            "Fe": ElementOverride(color=Color.from_hex("#A63B32")),
            "O": ElementOverride(radius=0.45),
        },
    ),
    scene=replace(DEFAULT_PROFILE.scene, ambient_light=0.7),
    render=replace(DEFAULT_PROFILE.render, width=1200, height=900, quality=5),
)
```

The profile sections are {class}`~atomic_povray.GeometryDefaults`,
{class}`~atomic_povray.StyleDefaults`, {class}`~atomic_povray.SceneDefaults`,
{class}`~atomic_povray.LabelDefaults`, and
{class}`~atomic_povray.RenderDefaults`.

## What a profile contains

| Section | Supplies defaults for | Examples |
| --- | --- | --- |
| `geometry` ({class}`~atomic_povray.GeometryDefaults`) | {func}`~atomic_povray.get_default_bonds` | `bond_scale`, `hydrogen_bond_max` |
| `style` ({class}`~atomic_povray.StyleDefaults`) | {class}`~atomic_povray.StyleConfig` | preset and size scales, bond radius, hydrogen-bond style, polyhedron transparency, finishes, `element_overrides` |
| `scene` ({class}`~atomic_povray.SceneDefaults`) | {class}`~atomic_povray.Camera`, {func}`~atomic_povray.get_default_light`, {func}`~atomic_povray.make_scene` | camera direction, up, width and angle; default-light settings; background color; ambient light |
| `labels` ({class}`~atomic_povray.LabelDefaults`) | {func}`~atomic_povray.label_atoms` | offset, size, thickness, font, color |
| `render` ({class}`~atomic_povray.RenderDefaults`) | {class}`~atomic_povray.RenderConfig` | image size, quality, antialiasing, executable, radiosity |

See each class in the API reference for the complete field list.

## Using a profile

Pass the same profile only to the stages whose defaults it should supply:

```python
bond_rules = get_default_bonds(structure, profile=MY_PROFILE)
style_config = StyleConfig(profile=MY_PROFILE)
camera = Camera.orthographic(
    direction=(0.0, 100.0, 0.0),
    target=(0.0, 0.0, 0.0),
    profile=MY_PROFILE,
)
light = get_default_light(camera, profile=MY_PROFILE)
scene = make_scene(
    styled.primitives,
    camera=camera,
    lights=(light,),
    profile=MY_PROFILE,
)
config = RenderConfig(profile=MY_PROFILE)
```

Explicit arguments override the corresponding profile fields. For render
settings that can be switched off (`radiosity`, `max_trace_level`,
`antialias_threshold`, `sampling_method`, `display_gamma`, `file_gamma`,
`additional_pov`, and `additional_ini`), an omitted argument uses the profile
value while an explicit `None` disables it, for example
`RenderConfig(profile=MY_PROFILE, radiosity=None)`.

## Atom appearance precedence

Atom appearance is resolved with this precedence:

| Priority | Source |
| --- | --- |
| 1 (fallback) | ASE color and covalent radius |
| 2 | profile `element_overrides` |
| 3 | per-scene `StyleConfig.default_atom` and `elements` |
| 4 | coordination and ASE-selection rules |
| 5 | source-atom and displayed-instance overrides |

Element overrides are partial: changing only Fe's color still uses ASE's Fe
radius. A per-scene `elements={"Fe": AtomStyle(radius=...)}` likewise retains
the profile color.

The profile's `atom_size_scale` is independent of these resolved radii and is
applied to them afterward. Selecting a `preset_style` changes the
representation but does not replace a profile's `atom_size_scale`; pass
`atom_size_scale=` directly to `StyleConfig` to override it for one scene.

## View variants

Named view variants can share a base profile while changing only scene
defaults. Camera direction, orientation, framing, and lighting can all live in
the profile; a structure-dependent target can still be passed explicitly:

```python
SIDE_PROFILE = replace(
    MY_PROFILE,
    scene=replace(
        MY_PROFILE.scene,
        camera_direction=(0.0, 100.0, 0.0),
        camera_up=(0.0, 0.0, 1.0),
        camera_width=20.0,
        light_intensity=1.8,
    ),
)
PERSPECTIVE_PROFILE = replace(
    MY_PROFILE,
    scene=replace(MY_PROFILE.scene, camera_angle=30.0),
)
```

`camera_width` sets the horizontal framing width for both orthographic and
perspective cameras. Set `camera_angle` only when you want an explicit
field-of-view override; see [Camera](camera-lighting.md#framing-and-projection).

See {repo}`examples/hematite_profile.py` and
{repo}`notebooks/hematite_profile.py` for matching project-owned profiles used
by the two hematite workflows.
