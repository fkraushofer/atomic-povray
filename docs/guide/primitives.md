# Adding other primitives

Styling turns atoms, bonds, and polyhedra into generic, renderer-independent
primitives: {class}`~atomic_povray.SpherePrimitive`,
{class}`~atomic_povray.CylinderPrimitive`,
{class}`~atomic_povray.TriangleMeshPrimitive`, and
{class}`~atomic_povray.TextPrimitive`. Any other scene content uses the same
primitive types and is passed to {func}`~atomic_povray.make_scene` through its
`extra_primitives` argument. This is the extension point for labels, unit-cell
edges, arrows, isosurfaces, and other externally generated objects.

## Atom labels

Labels are ordinary `TextPrimitive` objects. {func}`~atomic_povray.label_atoms`
consumes {class}`~atomic_povray.StyledGeometry` so it can place each label just
in front of the atom surface using the final resolved radius:

```python
labels = label_atoms(
    styled,
    camera=camera,
    selection=lambda atom: not atom.is_extension,
    offset=(0.15, 0.10, 0.02),
    size=0.4,
    font="timrom.ttf",
    color=Color(0.05, 0.05, 0.05),
)

scene = make_scene(
    styled.primitives,
    camera=camera,
    lights=(get_default_light(camera),),
    extra_primitives=labels,
)
```

The three `offset` components mean image-right, image-up, and toward-camera,
respectively, and the same offset is applied to every selected atom. Labels
face the camera in both orthographic and perspective scenes.

If `labels` is omitted, the default uses VESTA-style per-element numbering:
`O1`, `O2`, … and independently `Fe1`, `Fe2`, …. Numbering follows the original
ASE atom order even when elements are interleaved. The same convention is
available separately as
{func}`element_labels(structure.atoms) <atomic_povray.element_labels>`. Pass a
`labels=` callable to use another convention. For example, this displays the
zero-based ASE source index of each atom:

```python
labels = label_atoms(
    styled,
    camera=camera,
    labels=lambda atom: str(atom.key.source_index),
)
```

Returning an empty string suppresses the corresponding label.

Labels use POV-Ray TrueType text with left alignment. The default `timrom.ttf`
is normally bundled with POV-Ray; pass another font name or path when needed.
`material=` can replace the simple `color=` setting. `thickness` sets the
extrusion depth of the text relative to its `size`. Default label settings,
including font, size, and color, can be set once in a
[profile](profiles.md#what-a-profile-contains).

## Custom primitives

External modules can construct generic primitives and append them without the
core knowing their scientific meaning. For example, a unit-cell edge:

```python
cell_edge = CylinderPrimitive(
    start=(0, 0, 0),
    end=tuple(structure.cell[0]),
    radius=0.03,
    material=Material(Color(0.1, 0.1, 0.1)),
)

scene = make_scene(
    styled.primitives,
    camera=camera,
    extra_primitives=(cell_edge,),
)
```

`TriangleMeshPrimitive` is part of the generic primitive model so external
charge-density or convex-hull modules can insert triangle meshes. Set its
optional `normals` field to one normal per vertex for smooth POV-Ray `mesh2`
shading; when normals are omitted, faceted output is produced.

## Periodic images of primitives

Use {func}`~atomic_povray.primitive_images` to repeat any generic extra
primitive over integer unit-cell images without rebuilding it. The three ranges
use the same lattice-vector order, signs, and half-open convention as
`DisplayBounds.fractional_ranges`; fractional endpoints are deliberately not
accepted:

```python
positive_images = primitive_images(
    positive_iso,
    structure,
    ranges=((-1, 2), (0, 1), (0, 1)),
)
negative_images = primitive_images(
    negative_iso,
    structure,
    ranges=((-1, 2), (0, 1), (0, 1)),
)

scene = make_scene(
    styled.primitives,
    camera=camera,
    extra_primitives=positive_images + negative_images,
)
```

The example produces the original primitive and its neighboring images along
both −a and +a. Translations always use `structure.atoms.cell`; mesh faces,
normals, materials, and text orientation are reused unchanged. The
`positive_iso` and `negative_iso` meshes in this example come from the
{doc}`VASP isosurface plugin <plugins>`.
