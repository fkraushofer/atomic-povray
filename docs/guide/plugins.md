# Plugins

The repository's {repo}`plugins/` directory contains domain-specific helpers
that integrate with atomic-povray through its public primitive API. They
intentionally remain outside the `atomic_povray` package and are not installed
with it; run your script from the repository root, or copy the plugin into your
own project. Each plugin produces ordinary primitives that are passed to
{func}`~atomic_povray.make_scene` as `extra_primitives` (see
{doc}`primitives`).

## VASP isosurfaces

{repo}`plugins/vasp_isosurfaces.py` converts positive and negative
charge-density surfaces from a VASP volumetric file into
{class}`~atomic_povray.TriangleMeshPrimitive` objects. Its public `level`
argument uses the value shown by VESTA (electrons per bohr³), it treats the
grid as periodic by default, and it can persist the generated geometry in a
versioned `.npz` cache.

Install the additional mesh-extraction dependency:

```bash
python -m pip install scikit-image
```

### Generate and use the primitives directly

For a one-off render, generate the meshes and insert them into the scene
without writing cache files:

```python
from plugins.vasp_isosurfaces import vasp_isosurface_primitives

positive_iso, negative_iso = vasp_isosurface_primitives(
    "CHGDIFF",
    level=0.001,
)

scene = make_scene(
    # any other configuration here,
    extra_primitives=(positive_iso, negative_iso),
)
```

The default materials are translucent yellow for the positive surface and
translucent cyan for the negative surface. POV-Ray render `quality=9` is
required for this transparency:

```python
render = RenderConfig(
    # any other render configuration here,
    quality=9,
)
```

### Cache and reuse the geometry

For larger grids, generate and cache the meshes once:

```python
from plugins.vasp_isosurfaces import create_vasp_isosurface_cache

positive_iso, negative_iso = create_vasp_isosurface_cache(
    "CHGDIFF",
    "CHGDIFF_0.001.npz",
    level=0.001,
)
```

Load the cached geometry in later runs using the default yellow/cyan
materials:

```python
from plugins.vasp_isosurfaces import load_isosurface_meshes

positive_iso, negative_iso = load_isosurface_meshes("CHGDIFF_0.001.npz")

scene = make_scene(
    # any other configuration here,
    extra_primitives=(positive_iso, negative_iso),
)
```

Materials are not stored in the cache and can therefore be replaced without
recalculating the surfaces. See the module and function docstrings in
{repo}`plugins/vasp_isosurfaces.py` for the complete API. To repeat the
surfaces over neighboring unit cells, use
[`primitive_images`](primitives.md#periodic-images-of-primitives).

## Writing your own

A plugin needs no registration: any function that returns
{class}`~atomic_povray.SpherePrimitive`,
{class}`~atomic_povray.CylinderPrimitive`,
{class}`~atomic_povray.TriangleMeshPrimitive`, or
{class}`~atomic_povray.TextPrimitive` objects can feed `extra_primitives`. Keep
domain-specific calculations, such as isosurface extraction or arrow
placement, in the plugin and let atomic-povray handle only the generic
primitives and their serialization.
