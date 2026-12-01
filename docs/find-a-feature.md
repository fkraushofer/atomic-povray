# Find a feature

A task-oriented index of the user guide. Each row names the object to change
and the pipeline stage it belongs to: changing something only repeats that
stage and the stages after it.

## Structure and geometry

| I want to… | Use | Guide |
| --- | --- | --- |
| Read a POSCAR, CIF, XYZ, or other file | {func}`~atomic_povray.load_structure` | [Load a structure](guide/geometry.md#load-a-structure) |
| Show a supercell, or crop/offset the cell | `DisplayBounds(fractional_ranges=...)` | [Choose the displayed region](guide/geometry.md#choose-the-displayed-region) |
| Cut the structure along an arbitrary plane | {class}`~atomic_povray.CutoffPlane` | [Choose the displayed region](guide/geometry.md#choose-the-displayed-region) |
| Control which atoms outside the cell are shown | `BondRule(extension_mode=...)`, `allow_bond_extensions` | [Boundary atoms and bond extensions](guide/geometry.md#boundary-atoms-and-bond-extensions) |
| Add, remove, or change bonds | {class}`~atomic_povray.BondRuleSet` | [Configure bonds](guide/geometry.md#configure-bonds) |
| Show hydrogen bonds | default `default:hydrogen:O-H` rule | [How the defaults are chosen](guide/geometry.md#how-the-defaults-are-chosen) |
| Draw coordination polyhedra | `get_default_polyhedra`, `StyleConfig(preset_style="polyhedral")` | [Construct coordination polyhedra](guide/geometry.md#construct-coordination-polyhedra) |

## Appearance

| I want to… | Use | Guide |
| --- | --- | --- |
| Switch between ball-and-stick, space-filling, polyhedral | `StyleConfig(preset_style=...)` | [Presets](guide/styling.md#presets) |
| Change element colors or radii | `StyleConfig(elements=...)` | [Atom and bond defaults](guide/styling.md#atom-and-bond-defaults) |
| Make all atoms or bonds thicker/thinner | `atom_size_scale`, `bond_size_scale` | [Global size scales](guide/styling.md#global-size-scales) |
| Highlight surface atoms, adsorbates, or a selection | {class}`~atomic_povray.AtomSelectionRule` | [Selection rules](guide/styling.md#selection-rules) |
| Color atoms by coordination | {class}`~atomic_povray.CoordinationStyleRule` | [Coordination rules](guide/styling.md#coordination-rules) |
| Change or hide one specific atom | `source_atom_overrides`, `atom_instance_overrides` | [Individual atoms](guide/styling.md#individual-atoms) |
| Use dashed, dotted, or single-colored bonds | {class}`~atomic_povray.BondStyle` | [Bond styles](guide/styling.md#bond-styles) |
| Make polyhedra transparent or hide some | {class}`~atomic_povray.PolyhedronStyle`, overrides | [Polyhedron styles and visibility](guide/styling.md#polyhedron-styles-and-visibility) |
| Make surfaces shinier or matte | {class}`~atomic_povray.Finish` | [Finishes and materials](guide/styling.md#finishes-and-materials) |
| Keep colors and sizes consistent across a project | {class}`~atomic_povray.AtomicPovrayProfile` | {doc}`guide/profiles` |

## Labels and extra objects

| I want to… | Use | Guide |
| --- | --- | --- |
| Label atoms | {func}`~atomic_povray.label_atoms` | [Atom labels](guide/primitives.md#atom-labels) |
| Draw unit-cell edges, arrows, or custom meshes | primitives + `extra_primitives` | [Custom primitives](guide/primitives.md#custom-primitives) |
| Repeat a custom object over neighboring cells | {func}`~atomic_povray.primitive_images` | [Periodic images of primitives](guide/primitives.md#periodic-images-of-primitives) |
| Show VASP charge-density isosurfaces | `plugins/vasp_isosurfaces.py` | {doc}`guide/plugins` |

## View, lighting, and depth

| I want to… | Use | Guide |
| --- | --- | --- |
| Choose the viewing direction and image orientation | `Camera(direction=..., up=...)` | [Camera](guide/camera-lighting.md#camera) |
| Zoom, or switch to perspective | `width`, {meth}`Camera.perspective() <atomic_povray.Camera.perspective>` | [Framing and projection](guide/camera-lighting.md#framing-and-projection) |
| Change light direction, softness, or add lights | {class}`~atomic_povray.AreaLight`, {class}`~atomic_povray.PointLight` | [Lights](guide/camera-lighting.md#lights) |
| Brighten shadows | `make_scene(ambient_light=...)` | [Ambient light](guide/camera-lighting.md#ambient-light) |
| Get realistic indirect illumination | `RenderConfig(radiosity=Radiosity())` | [Radiosity](guide/camera-lighting.md#radiosity) |
| Fade deeper layers of a slab | {class}`~atomic_povray.DepthShading` | [Depth shading](guide/depth-cues.md#depth-shading) |
| Fade with distance from the camera | {class}`~atomic_povray.Fog` | [Fog](guide/depth-cues.md#fog) |
| Change the background, or make it transparent | {class}`~atomic_povray.Background`, `RenderConfig(transparent=True)` | [Background](guide/depth-cues.md#background) |

## Rendering and workflow

| I want to… | Use | Guide |
| --- | --- | --- |
| Tell atomic-povray where POV-Ray is | `RenderConfig(executable=...)`, `POVRAY` variable | {ref}`configure-the-pov-ray-executable` |
| Set image size, quality, or antialiasing | {class}`~atomic_povray.RenderConfig` | [Render settings](guide/rendering.md#render-settings) |
| Render quickly while iterating | `RenderConfig(quality=3)` | [Choosing a render quality](guide/rendering.md#choosing-a-render-quality) |
| Get a `.pov` file to edit or render by hand | {func}`~atomic_povray.write_scene`, {func}`~atomic_povray.write_ini` | [Standalone export](guide/rendering.md#standalone-pov-and-ini-export) |
| Tune the view with sliders in Jupyter | {func}`~atomic_povray.interactive_render` | {doc}`guide/interactive` |
| Render many files the same way | `examples/render_batch.py` | {doc}`examples` |
| Use a POV-Ray feature not covered by the API | `additional_pov`, `additional_ini` | [Raw POV-Ray additions](guide/rendering.md#raw-pov-ray-additions) |
