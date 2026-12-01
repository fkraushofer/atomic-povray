# Quickstart

## How a render is built

An atomic-povray image is assembled in four main steps:

1. {doc}`Construct the geometry <guide/geometry>`: load the structure, choose
   which periodic region to display, and determine bonds and coordination
   polyhedra.
2. {doc}`Add other primitives <guide/primitives>`: optionally add labels,
   isosurfaces, unit-cell edges, arrows, or custom meshes.
3. {doc}`Style atoms, bonds, and polyhedra <guide/styling>`: choose colors,
   sizes, materials, and visibility.
4. Set up and render the scene: position the
   {doc}`camera and lights <guide/camera-lighting>`, optionally add
   {doc}`depth cues <guide/depth-cues>`, then
   {doc}`write or render <guide/rendering>` the POV-Ray scene.

Geometry construction performs the periodic neighbor search and is normally
the most expensive Python step. The resulting geometry can be reused while
changing styles, the camera, lighting, or render quality. Most changes to a
figure only require repeating the current step and the steps after it; for
example, changing the camera does not repeat periodic bond discovery.

## A minimal render

```python
from atomic_povray import (
    Camera,
    DisplayBounds,
    RenderConfig,
    StyleConfig,
    apply_styles,
    build_geometry,
    get_default_bonds,
    get_default_light,
    load_structure,
    make_scene,
    render_scene,
)

# 1. Geometry: the expensive stage.
structure = load_structure("POSCAR")
bond_rules = get_default_bonds(structure)

geometry = build_geometry(
    structure,
    bond_rules=bond_rules,
    bounds=DisplayBounds(
        fractional_ranges=((0, 2), (0, 2), (0, 1)),
    ),
)

# 3. Styling: geometry -> renderer-independent primitives.
style_config = StyleConfig()
styled = apply_styles(geometry, style_config)

# 4. Scene and rendering.
camera = Camera.orthographic(
    direction=(0, 100, 0),
    target=(0, 0, 0),
    up=(0, 0, 1),
    width=20,
)
scene = make_scene(
    styled.primitives,
    camera=camera,
    lights=(get_default_light(camera),),
)
render_scene(scene, "structure.png", RenderConfig(quality=5))
```

The main functions used here are
{func}`~atomic_povray.load_structure`,
{func}`~atomic_povray.get_default_bonds`,
{func}`~atomic_povray.build_geometry`,
{func}`~atomic_povray.apply_styles`,
{func}`~atomic_povray.make_scene`, and
{func}`~atomic_povray.render_scene`.
`render_scene` needs a POV-Ray executable; see
{ref}`configure-the-pov-ray-executable`.

## Notebooks and scripts

The same code can be run interactively in a Jupyter notebook or saved as a
standalone `.py` script. Notebooks are convenient for inspecting bond rules and
repeatedly adjusting styles or the camera. Scripts are preferable for
reproducible figures, command-line use, and batch rendering. In a notebook,
display the finished image with:

```python
from IPython.display import Image

Image(filename="structure.png")
```

See the {repo}`minimal notebook <notebooks/prototype_workflow.ipynb>` and the
{repo}`minimal script <examples/minimal_workflow.py>` for complete versions,
and {doc}`examples` for more elaborate workflows.
