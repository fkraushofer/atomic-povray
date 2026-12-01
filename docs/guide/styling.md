# Styling atoms, bonds, and polyhedra

{func}`~atomic_povray.apply_styles` resolves a
{class}`~atomic_povray.GeometryModel` and a
{class}`~atomic_povray.StyleConfig` into a
{class}`~atomic_povray.StyledGeometry`, whose `primitives` are passed to the
scene. Structural atoms and bonds never carry colors or materials themselves;
all appearance is decided here. Restyling therefore never repeats the periodic
bond search.

## Atom and bond defaults

Atom colors and radii fall back field by field to ASE's Jmol colors and
covalent radii. Explicit element styles therefore only need to contain the
properties that differ:

```python
style_config = StyleConfig(
    elements={
        "Fe": AtomStyle(color=Color.from_hex("#A63B32")),
        "O": AtomStyle(radius=0.4),
    },
)
```

### Presets

The default preset is a ball-and-stick representation: all resolved atom radii
are multiplied by `0.4`, bonds are drawn, polyhedra are not drawn, and the
default ordinary bond radius is `0.08` Å. The atom scale is global and is
applied after element, coordination, selection, and individual-atom radius
overrides.

Use the built-in presets directly when switching representations:

```python
style_config = StyleConfig(preset_style="ball_and_stick")
style_config = StyleConfig(preset_style="space_filling")
style_config = StyleConfig(preset_style="polyhedral")
```

Without a custom profile, `space_filling` uses an atom scale of `1.0` and omits
bond primitives. Bond geometry is retained, so coordination-dependent styles
remain available and switching presets does not require rebuilding geometry.
`polyhedral` is similar to `ball_and_stick`, but also sets `draw_polyhedra` to
`True`.

### Global size scales

Override the global atom and bond scales independently when needed. Both are
applied after resolving default or explicit per-style radii:

```python
style_config = StyleConfig(
    atom_size_scale=0.55,
    bond_size_scale=1.25,
)
```

An explicit `StyleConfig.atom_size_scale` overrides everything. Otherwise, a
{doc}`profile's <profiles>` `atom_size_scale` survives preset selection, and
the preset's scale applies only when neither is supplied.

## Atom style rules and overrides

Atom appearance resolves from the general element style through increasingly
specific partial overrides:

```text
global default
→ element style
→ coordination rules
→ selection rules
→ source-atom override
→ displayed-instance override
```

Later matching rules win within a category, and partial overrides retain
properties they do not specify.

### Selection rules

An {class}`~atomic_povray.AtomSelectionRule` receives the original ASE `Atoms`
and may return one index, a one-dimensional integer sequence, or a Boolean
mask. The selector is evaluated once per styling call and applies to every
displayed image of each selected source atom:

```python
style_config = StyleConfig(
    elements={"O": AtomStyle(0.34, oxygen_color)},
    selection_rules=(
        AtomSelectionRule(
            selector=lambda atoms: (
                (np.asarray(atoms.get_chemical_symbols()) == "O")
                & (atoms.positions[:, 2] > 26.0)
            ),
            style=AtomStyleOverride(color=surface_oxygen_color),
        ),
    ),
)
```

### Coordination rules

Coordination is calculated during geometry construction from the complete
periodic bond-rule environment, before display clipping. A boundary atom
therefore does not appear undercoordinated merely because one of its neighbors
is outside the rendered region. Use
{class}`~atomic_povray.CoordinationStyleRule` to style atoms by coordination:

```python
style_config = StyleConfig(
    ...,
    coordination_rules=(
        CoordinationStyleRule(
            element="Fe",
            coordination=4,
            neighbor_elements={"O"},
            bond_rules={"Fe-O"},
            style=AtomStyleOverride(color=tetrahedral_fe_color),
        ),
        CoordinationStyleRule(
            element="Fe",
            coordination=6,
            neighbor_elements={"O"},
            bond_rules={"Fe-O"},
            style=AtomStyleOverride(color=octahedral_fe_color),
        ),
    ),
)
```

### Individual atoms

Use `source_atom_overrides={17: ...}` for ASE atom 17 in every displayed
replication, or `atom_instance_overrides={AtomKey(17, (1, 0, 0)): ...}` for one
particular periodic image. Setting `visible=False` also removes bonds incident
to that atom. Split-color solid bonds automatically use the final resolved
endpoint colors.

## Bond styles

Map bond-rule names to {class}`~atomic_povray.BondStyle` objects to override
their appearance. For example, the automatically generated covalent and
hydrogen O-H rules can be styled independently:

```python
style_config = StyleConfig(
    ...,
    bonds={
        "default:covalent:O-H": BondStyle(radius=0.07),
        "default:hydrogen:O-H": BondStyle(
            style="dashed",
            segments=4,
            radius=0.05,
            color=Color(0.7, 0.7, 0.7),
        ),
    },
)
```

Dashed bonds divide the visible span between the atom surfaces into the
requested number of equal cylinders with equal-sized gaps. Dotted bonds place
the requested number of spheres along that span, with one dot radius of
clearance from each atom surface. For both styles, `segments` is the number of
visible pieces and `radius` is the cylinder or sphere radius.

Dashed and dotted bonds are always rendered in a single color. They use their
explicit `color` or full `material`, then `default_bond.color`, and finally the
resolved color of the bond rule's first endpoint. Solid bonds retain the
default two-color split based on their atom colors unless a color or material
override applies.

## Polyhedron styles and visibility

Style polyhedra independently from the geometry that defines their vertices
with {class}`~atomic_povray.PolyhedronStyle`:

```python
style_config = StyleConfig(
    preset_style="polyhedral",
    polyhedra={
        "Fe-O": PolyhedronStyle(
            # Inherit the resolved Fe color, changing only transparency.
            alpha=0.55,
            filter=0.15,
            edges=PolyhedronEdgeStyle(
                visible=True,
                radius=0.025,
                color=Color(0.25, 0.08, 0.05),
            ),
        ),
    },
)
```

`draw_atoms`, `draw_bonds`, and `draw_polyhedra` are independent `StyleConfig`
controls. Face colors inherit the resolved central-atom color unless the
polyhedron style supplies a color or material.

:::{note}
If `draw_polyhedra` is `False`, no polyhedra are drawn, regardless of their
individual visibility rules. It is `False` for all presets except
`polyhedral`.
:::

Use `polyhedron_source_overrides` to change every displayed periodic image of a
polyhedron centered on a particular ASE source atom. Keys are zero-based ASE
atom indices:

```python
style_config = StyleConfig(
    polyhedron_source_overrides={
        # Make source atom 12's polyhedra more transparent in every replication.
        12: PolyhedronStyleOverride(transmit=0.7),
        # Do not render any polyhedron centered on source atom 17.
        17: PolyhedronStyleOverride(visible=False),
    },
)
```

Use `polyhedron_instance_overrides` when only one displayed periodic image
should change. `AtomKey(source_index, image_shift)` identifies the source atom
and its lattice translation:

```python
style_config = StyleConfig(
    polyhedron_instance_overrides={
        AtomKey(12, (1, 0, 0)): PolyhedronStyleOverride(visible=False),
    },
)
```

The same visibility mechanism is available for atoms through
`source_atom_overrides={17: AtomStyleOverride(visible=False)}` and
`atom_instance_overrides={AtomKey(17, (1, 0, 0)): AtomStyleOverride(visible=False)}`.
Hiding an atom also suppresses bonds that terminate at it; hiding a polyhedron
affects only that polyhedron.

For interactive styling without rebuilding geometry, generate visibility
overrides from the source structure:

```python
z_min = 20.0
hide_below = {
    index: PolyhedronStyleOverride(visible=False)
    for index, (symbol, position) in enumerate(
        zip(structure.atoms.get_chemical_symbols(), structure.atoms.positions)
    )
    if symbol == "Fe" and position[2] <= z_min
}
style_config = StyleConfig(polyhedron_source_overrides=hide_below)
```

Square-planar and other coplanar polyhedra are effectively flat meshes; they
are emitted with two-sided lighting (POV-Ray `double_illuminate`) so both faces
are lit.

## Transparency

Set `filter`, `transmit`, or `alpha` directly on `PolyhedronStyle` to retain
the inherited RGB components while overriding only transparency. These fields
also work in `PolyhedronStyleOverride`. If `color` is supplied, they modify
that color instead. A full `material` remains the highest-precedence override.

By default, polyhedron faces inherit the resolved center-atom RGB color and use
`filter=0.05, transmit=0.3`. Override either component in
`default_polyhedron`, a named polyhedron style, or a source/instance override
when a different transparency is desired.

POV-Ray distinguishes neutral transmission from colored filtering:

```python
Color(0.8, 0.2, 0.1, alpha=0.6)               # transmit=0.4
Color(0.8, 0.2, 0.1, filter=0.3)              # tinted transmission
Color(0.8, 0.2, 0.1, filter=0.2, transmit=0.3)
```

`alpha` is exactly an opacity alias for `1 - transmit`; passing both `alpha`
and `transmit` raises an error. `filter` may be combined with either form. All
transparency components must lie between 0 and 1.

:::{important}
POV-Ray only renders transparency and refraction at render quality 9 or
higher. See [Rendering and file output](rendering.md#rendering-and-file-output).
:::

## Finishes and materials

Atoms and bonds have distinct built-in {class}`~atomic_povray.Finish`
defaults. Both use ambient `0.10`, diffuse `0.60`, and Phong size `10`; atoms
use Phong `0.30`, while bonds use Phong `0.0`. Together with the automatic ASE
colors/radii and the default bond radius of `0.08` Å, no appearance declaration
is required:

```python
style_config = StyleConfig()
```

Override them independently with `default_atom_finish=` or
`default_bond_finish=` (and polyhedra with `default_polyhedron_finish=`). The
compatibility argument `default_finish=` sets one shared finish for atoms,
bonds, and polyhedra, taking precedence over all three type-specific
defaults. Each material's `ambient` coefficient is multiplied by
the scene-level `ambient_light` in POV-Ray; see
[Camera and lighting](rendering.md#camera-and-lighting).

Override only the finish while retaining the atom or bond color with
`AtomStyle(..., finish=another_finish)` or
`BondStyle(..., finish=another_finish)`. Supplying
`material=Material(...)` overrides both color and finish. The resolution order
is:

1. an explicit `material`;
2. an explicit `finish`, combined with the style color;
3. the corresponding atom or bond default finish, combined with the style
   color.

`BondStyle.material_template` remains available for compatibility with the
first prototype, but `finish=` is clearer for new code because a finish has no
dummy pigment color.

## Depth shading

Directional {class}`~atomic_povray.DepthShading` is resolved into primitive
colors during `apply_styles`:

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
exponentially and is `1/e` after `decay_length`. Spheres use their centers,
cylinders their midpoints, and meshes their optional `reference_position` or
otherwise the mean of their vertices. Coordination polyhedra set this reference
to their central atom.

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

For a camera-relative alternative, see
[Background and fog](rendering.md#background-and-fog).
