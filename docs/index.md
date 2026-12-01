# atomic-povray

atomic-povray renders atomic structures from the
[Atomic Simulation Environment](https://ase.gitlab.io/ase/) (ASE) with
[POV-Ray](https://www.povray.org/). It offers more extensive features and
higher-level defaults than ASE's built-in POV-Ray writer: it reads any
ASE-supported structure file, constructs a finite, replicated and cropped
atomic geometry, resolves periodic bonds, converts the resulting geometry into
renderer-independent primitives, and only then writes or renders a POV-Ray
scene.

Its features are strongly inspired by [VESTA](https://jp-minerals.org/vesta/en/),
but with reproducible scene construction and rendering, as well as reusable
profiles for maintaining consistent atom styles, lighting, and other settings
within a project. Rendering features and behavior are based on the earlier
pure POV-Ray `vaspviewCode` by [@schmid-iap](https://github.com/schmid-iap).

atomic-povray generates a POV-Ray SDL file and then executes the POV-Ray engine
as a subprocess to render it. Alternatively, it can write only the SDL file for
manual rendering.

## Features

- [Flexible structure display](guide/geometry.md#choose-the-displayed-region),
  including cell replication, fractional cropping, Cartesian clipping, and
  boundary atoms
- [Chemically configurable periodic bonds](guide/geometry.md#configure-bonds),
  including bonds across unit-cell and display boundaries
- [Coordination polyhedra](guide/geometry.md#construct-coordination-polyhedra)
  with complete periodic environments and independently configurable
  appearance
- [Layered atom, bond, and polyhedron styling](guide/styling.md) using
  elements, coordination, ASE selections, source atoms, or individual periodic
  images
- [Additional scene primitives](guide/primitives.md), including labels, unit
  cells, arrows, isosurfaces, and custom triangle meshes
- [Cameras and lighting](guide/camera-lighting.md), including orthographic and
  perspective cameras, soft area lights, ambient light, and radiosity
- [Depth cues](guide/depth-cues.md): directional depth shading, fog, and
  (transparent) backgrounds
- [Direct rendering or standalone export](guide/rendering.md) with full
  control over image size, quality, antialiasing, and transparency
- [Selected-variable interactive previews](guide/interactive.md) with
  asynchronous, headless POV-Ray rendering in Jupyter
- [Notebook, script, and batch workflows](examples.md) with
  [reusable project profiles](guide/profiles.md) and direct POV-Ray SDL/INI
  output

```{toctree}
:maxdepth: 1
:caption: Getting started

installation
quickstart
examples
find-a-feature
```

```{toctree}
:maxdepth: 1
:caption: User guide

guide/geometry
guide/primitives
guide/styling
guide/camera-lighting
guide/depth-cues
guide/rendering
guide/profiles
guide/interactive
guide/plugins
```

```{toctree}
:maxdepth: 1
:caption: Reference

api/index
design
development
```
