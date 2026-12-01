# atomic-povray

[![Documentation](https://readthedocs.org/projects/atomic-povray/badge/?version=latest)](https://atomic-povray.readthedocs.io/en/latest/)

atomic-povray renders atomic structures from the
[Atomic Simulation Environment](https://ase.gitlab.io/ase/) (ASE) with
[POV-Ray](https://www.povray.org/), with more extensive features and
higher-level defaults than ASE's built-in POV-Ray writer. It reads any
ASE-supported structure file, constructs a finite, replicated and cropped
atomic geometry, resolves periodic bonds, converts the geometry into
renderer-independent primitives, and only then writes or renders a POV-Ray
scene.

Its features are strongly inspired by [VESTA](https://jp-minerals.org/vesta/en/),
but with reproducible scene construction and rendering, as well as reusable
profiles for consistent atom styles, lighting, and other settings within a
project. Rendering features and behavior are based on the earlier pure POV-Ray
`vaspviewCode` by [@schmid-iap](https://github.com/schmid-iap).

**Documentation: <https://atomic-povray.readthedocs.io/>**

## Features

- [Flexible structure display](https://atomic-povray.readthedocs.io/en/latest/guide/geometry.html#choose-the-displayed-region):
  cell replication, fractional cropping, Cartesian clipping, and boundary atoms
- [Chemically configurable periodic bonds](https://atomic-povray.readthedocs.io/en/latest/guide/geometry.html#configure-bonds),
  including bonds across unit-cell and display boundaries
- [Coordination polyhedra](https://atomic-povray.readthedocs.io/en/latest/guide/geometry.html#construct-coordination-polyhedra)
  with complete periodic environments
- [Layered atom, bond, and polyhedron styling](https://atomic-povray.readthedocs.io/en/latest/guide/styling.html)
  by element, coordination, ASE selection, source atom, or individual periodic
  image
- [Labels and custom primitives](https://atomic-povray.readthedocs.io/en/latest/guide/primitives.html)
  such as unit cells, arrows, isosurfaces, and triangle meshes
- [Cameras and lighting](https://atomic-povray.readthedocs.io/en/latest/guide/camera-lighting.html),
  [depth shading and fog](https://atomic-povray.readthedocs.io/en/latest/guide/depth-cues.html),
  transparency, and radiosity
- [Interactive previews in Jupyter](https://atomic-povray.readthedocs.io/en/latest/guide/interactive.html)
  with asynchronous, headless POV-Ray rendering
- [Reusable project profiles](https://atomic-povray.readthedocs.io/en/latest/guide/profiles.html)
  and [direct rendering or standalone `.pov`/`.ini` export](https://atomic-povray.readthedocs.io/en/latest/guide/rendering.html)

## Installation

```bash
conda create -n atomic-povray python=3.12 povray -c conda-forge
conda activate atomic-povray
cd path/to/atomic-povray          # the folder containing pyproject.toml
python -m pip install .           # or ".[notebook]" for Jupyter support
```

The `povray` Conda package puts the renderer on `PATH`; a system installation
works too. See
[Installation](https://atomic-povray.readthedocs.io/en/latest/installation.html)
for optional extras and for pointing atomic-povray at a POV-Ray executable,
for example on Windows.

## Quick example

```python
from atomic_povray import (
    Camera, DisplayBounds, RenderConfig, StyleConfig, apply_styles,
    build_geometry, get_default_bonds, get_default_light, load_structure,
    make_scene, render_scene,
)

structure = load_structure("POSCAR")
geometry = build_geometry(
    structure,
    bond_rules=get_default_bonds(structure),
    bounds=DisplayBounds(fractional_ranges=((0, 2), (0, 2), (0, 1))),
)
styled = apply_styles(geometry, StyleConfig())

camera = Camera.orthographic(
    direction=(0, 100, 0), target=(0, 0, 0), up=(0, 0, 1), width=20,
)
scene = make_scene(
    styled.primitives, camera=camera, lights=(get_default_light(camera),),
)
render_scene(scene, "structure.png", RenderConfig(quality=5))
```

Geometry construction is the expensive step; styles, camera, lighting, and
render settings can all be changed without repeating it. The
[Quickstart](https://atomic-povray.readthedocs.io/en/latest/quickstart.html)
explains each stage.

## Examples

Example scripts are in [`examples/`](examples/) and notebooks in
[`notebooks/`](notebooks/); run the scripts as modules from the repository
root, for example `python -m examples.minimal_workflow` or
`python -m examples.render_file POSCAR --quality 3`. See
[Examples](https://atomic-povray.readthedocs.io/en/latest/examples.html) for
what each one demonstrates. Optional domain-specific helpers, such as VASP
isosurfaces, are in [`plugins/`](plugins/).

## Development

```bash
python -m pip install -e ".[test,docs]"
python -m pytest
python -m sphinx -W --keep-going -b html docs docs/_build/html
```

See [Development](https://atomic-povray.readthedocs.io/en/latest/development.html)
for details.

## License

GPL-3.0-or-later; see [LICENSE](LICENSE).
