# Constructing the geometry

Geometry construction loads a structure, decides which periodic region is
displayed, discovers bonds across unit-cell and display boundaries, and
optionally builds coordination polyhedra. It is the only stage that performs
neighbor searches, and its result, a {class}`~atomic_povray.GeometryModel`,
can be reused for any number of styles, cameras, and renders.

## Load a structure

{func}`~atomic_povray.load_structure` reads any file format supported by
{func}`ase.io.read` and wraps the resulting {class}`ase.Atoms` in a
{class}`~atomic_povray.StructureModel`. The original ASE object remains
available as `structure.atoms`:

```python
from atomic_povray import load_structure

structure = load_structure("POSCAR")
structure.atoms.get_chemical_formula()
```

## Choose the displayed region

{class}`~atomic_povray.DisplayBounds` is the only boundary model. Its three
fractional `(min, max)` ranges correspond to the three unit-cell vectors and
simultaneously define replication, offset, and fractional cropping:

```python
bounds = DisplayBounds(
    fractional_ranges=((-2.0, 2.0), (-1.5, 1.5), (0.45, 0.75)),
)
```

Ranges are half-open: the lower endpoint is included and the upper endpoint is
excluded. Thus `(0.0, 3.0)` gives exactly three copies along that lattice
vector, while non-integer endpoints crop or offset the displayed region.

Optional Cartesian {class}`~atomic_povray.CutoffPlane` objects remove
everything beyond their normal:

```python
bounds = DisplayBounds(
    fractional_ranges=((0.0, 3.0), (0.0, 2.0), (0.0, 1.0)),
    cutoff_planes=(
        CutoffPlane(normal=(1.0, 1.0, 0.0), distance=12.0),
    ),
)
```

The normal is normalized internally; `distance` is the signed perpendicular
distance from the Cartesian origin. A point is retained when
`unit(normal) · position <= distance`.

### Boundary atoms and bond extensions

Every displayed atom is either a *primary* atom satisfying all fractional
ranges and cutoff planes, or a *bond-extension* atom outside at least one such
boundary. Extension atoms are admitted only as direct endpoints of bonds
initiated from primary atoms. They never initiate another neighbor search, so
extensions cannot grow recursively beyond the first outside atom.

Each displayed atom is identified by an {class}`~atomic_povray.AtomKey`, the
pair `(source_index, image_shift)` of its zero-based ASE index and the
integer lattice translation of its periodic image. This identity is stable and
is used again for per-instance styling.

The default {class}`~atomic_povray.BondRule` is asymmetric and uses its
declared element order:

```python
BondRule("Fe", "O", 0.1, 2.45)
```

This lets an in-bounds Fe pull in a bonded O outside the boundary, matching
VESTA's default behavior. It does not let an in-bounds O pull in an Fe. To
search in both directions, request it explicitly:

```python
BondRule("Fe", "O", 0.1, 2.45, extension_mode="symmetric")
```

Use `extension_mode="none"` to suppress extensions for that rule. Each cutoff
plane can independently forbid bond extensions across itself:

```python
bounds = DisplayBounds(
    cutoff_planes=(
        CutoffPlane(
            normal=(1.0, 0.0, 0.0),
            distance=12.0,
            allow_bond_extensions=False,
        ),
    )
)
```

The six fractional range faces follow the same default: extensions are
allowed. Their lower and upper faces can be configured separately:

```python
bounds = DisplayBounds(
    fractional_ranges=((0.0, 2.0), (0.0, 1.0), (0.0, 1.0)),
    lower_allow_bond_extensions=(True, True, True),
    upper_allow_bond_extensions=(False, True, True),
)
```

The example above disables extensions through the upper face normal to the
first lattice vector while retaining them at the other five faces.

## Configure bonds

Generate bond rules explicitly before geometry construction. This makes the
exact rule set inspectable and editable; {func}`~atomic_povray.build_geometry`
never adds hidden rules. Pass an empty iterable to request an atom-only
geometry intentionally and without a warning:

```python
bond_rules = get_default_bonds(structure)
geometry = build_geometry(structure, bond_rules=bond_rules)
geometry_without_bonds = build_geometry(structure, bond_rules=())
```

If `bond_rules` is omitted, `build_geometry()` also produces atom-only
geometry, but warns that default rules may have been forgotten. It never
generates or adds bond rules implicitly.

### Inspect and edit the default rules

{func}`~atomic_povray.get_default_bonds` returns an ordinary, editable
{class}`~atomic_povray.BondRuleSet`. The call prints a table containing each
rule name, element pair, half-open distance range, and boundary-extension
direction:

```python
# Cell 1: load the structure and inspect the generated defaults.
structure = load_structure("POSCAR")
bond_rules = get_default_bonds(structure, bond_scale=1.2)
```

Distance ranges are half-open: the minimum is included and the maximum is
excluded. Adjacent rules for the same element pair can therefore share a cutoff
without claiming the same bond. Every rule has a unique name, which is also
used later as its key in `StyleConfig.bonds`; use distinct names when adjacent
ranges should receive different styles.

For a metal-metal bond such as Pt-Pt, add an explicit rule in the next cell,
because metal-metal pairs are deliberately excluded from the chemical
defaults:

```python
# Cell 2: make any project-specific changes before geometry is built.
bond_rules.remove("default:Fe-H")
bond_rules.update("default:Fe-O", max_distance=2.45)
bond_rules.remove_pair("H", "H")
bond_rules.add(
    BondRule(
        "Pt",
        "Pt",
        0.0,
        3.1,
        name="custom:Pt-Pt",
        extension_mode="symmetric",
    )
)
bond_rules.print_table()  # Optional: inspect the modified rules.

# Cell 3: this is the expensive stage.
geometry = build_geometry(structure, bond_rules=bond_rules)
```

The 3.1 Å Pt-Pt cutoff is only an example; choose it from the relevant
nearest-neighbor distances in the structure. Pass `print_table=False` to
`get_default_bonds` when the summary is not wanted.

### How the defaults are chosen

Ordinary cutoffs are `bond_scale` times the sum of the two ASE covalent radii.
Heteronuclear metal/non-metal rules are oriented from metal to non-metal, so
the default asymmetric boundary extension completes coordination shells around
in-bounds metals. Homonuclear rules may also extend past boundaries.

When O and H are both present, the returned set contains adjacent covalent O-H
and hydrogen O···H ranges. The hydrogen-bond maximum is 2.1 Å by default
(the profile's `geometry.hydrogen_bond_max`), independent of `bond_scale`,
uses `extension_mode="none"`, and receives a
dashed default style. It remains an ordinary rule and can be changed
separately:

```python
bond_rules.update("default:hydrogen:O-H", max_distance=2.3)
```

Use `include_pairs={("Fe", "Fe")}` to admit a pair excluded by the default
chemical policy, or `exclude_pairs={("Fe", "H")}` to suppress an otherwise
eligible pair.

The element data are read from ASE rather than copied from VESTA. ASE's
covalent radii are based on Cordero *et al.*, “Covalent radii revisited”
([DOI: 10.1039/B801115J](https://doi.org/10.1039/B801115J)); colors use ASE's
Jmol color table. VESTA inspired the conservative candidate-pair policy and
editable workflow, but no VESTA data files are redistributed.

## Construct coordination polyhedra

Polyhedra reuse the complete periodic environments produced by the bond rules,
then calculate the ligand hull with SciPy. To obtain useful defaults for the
`polyhedral` style preset, infer metal centers from the finalized directional
bond rules with {func}`~atomic_povray.get_default_polyhedra`:

```python
bond_rules = get_default_bonds(structure)
# Apply any bond-rule additions, edits, or removals first.
polyhedron_rules = get_default_polyhedra(bond_rules)

geometry = build_geometry(
    structure,
    bond_rules=bond_rules,
    polyhedron_rules=polyhedron_rules,
)
styled = apply_styles(geometry, StyleConfig(preset_style="polyhedral"))
```

The generator selects metals that occur on the originating side of an
asymmetric metal-to-nonmetal rule. It does not generate O-, C-, or H-centered
polyhedra. Each generated center uses all bonds found around it rather than
only the rule that caused its selection, so an Fe polyhedron can include O as
well as another bonded ligand such as C from an adsorbed CO. Generated rules
use complete boundary environments and silently skip centers with too few
ligands to form a polyhedron.

Use `include_centers={"Si"}` for centers excluded from the conservative metal
policy, or `exclude_centers={"Na"}` to remove an inferred center. The returned
{class}`~atomic_povray.PolyhedronRuleSet` is editable with `add`, `update`,
`remove`, and `clear`, in the same way as `BondRuleSet`.

### Manual polyhedron rules

For exact control, define {class}`~atomic_povray.CoordinationPolyhedronRule`
objects manually:

```python
polyhedron_rules = (
    CoordinationPolyhedronRule(
        center_element="Fe",
        name="Fe-O",
        ligand_elements={"O"},
        bond_rules={"default:Fe-O"},
        boundary_mode="complete",
    ),
)
geometry = build_geometry(
    structure,
    bond_rules=bond_rules,
    polyhedron_rules=polyhedron_rules,
)
```

The default `boundary_mode="complete"` builds the full one-hop ligand shell
around every in-bounds center, including ligands outside the display region.
Use `"visible"` to restrict hull vertices to displayed atom instances.
`center_selector` is called with the underlying ASE `Atoms` object
(`structure.atoms`) and accepts the same integer-index, integer-sequence, or
Boolean-mask results as atom selection rules. Ligands can be filtered by
element and bond-rule ID. `expansion` moves every vertex radially by an
absolute distance in Å.

Three-dimensional environments use a convex hull with outward-oriented
triangles. Coplanar environments use a deterministic projected polygon, so
square-planar coordination is supported. Optional edge cylinders contain only
true polyhedron edges, not triangulation diagonals across flat faces.

Centers whose ligands cannot form a polyhedron (fewer than three, or all
collinear) are skipped. By default a warning is emitted; set
`on_degenerate="ignore"` to skip silently or `"error"` to raise instead. The
numerical tolerances `position_tolerance`, `rank_tolerance`, and
`coplanar_angle_tolerance` rarely need changing; see
{class}`~atomic_povray.CoordinationPolyhedronRule`.

When the desired subset is already known before geometry construction, prefer a
polyhedron rule's `center_selector`. For example, this builds Fe-centered
polyhedra only above a Cartesian z coordinate of 20 Å:

```python
polyhedron_rules = (
    CoordinationPolyhedronRule(
        center_element="Fe",
        name="Fe-O",
        ligand_elements={"O"},
        bond_rules={"default:Fe-O"},
        center_selector=lambda ase_atoms: ase_atoms.positions[:, 2] > 20.0,
    ),
)
```

Polyhedra are built during geometry construction but are only drawn when the
style enables them; see
[Polyhedron styles and visibility](styling.md#polyhedron-styles-and-visibility).

## Inspect the result

A {class}`~atomic_povray.GeometryModel` is an immutable, renderer-independent
description of what will be displayed. It contains no colors or materials:

```python
len(geometry.atoms)             # all displayed atom instances
len(geometry.primary_atoms)     # instances inside the bounds
len(geometry.extension_atoms)   # one-hop bond-extension atoms
len(geometry.bonds)
len(geometry.polyhedra)

atom = geometry.atoms[0]
atom.key, atom.symbol, atom.position, atom.is_extension
```

The geometry also records the complete periodic bond-rule environment of every
source atom, before display clipping. Coordination-dependent styles use this
environment, so a boundary atom does not appear undercoordinated merely because
one of its neighbors lies outside the rendered region.
