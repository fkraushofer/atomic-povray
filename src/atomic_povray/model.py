"""Renderer-independent structural and geometry data models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

if TYPE_CHECKING:
    from ase import Atoms

Vec3 = tuple[float, float, float]
ImageShift = tuple[int, int, int]


@dataclass(frozen=True, order=True)
class AtomKey:
    """Stable identity for one displayed periodic image of a source atom.

    Keys are hashable and ordered, so they can index dictionaries and give a
    deterministic sort order.

    Parameters
    ----------
    source_index
        Index of the atom in the source ASE ``Atoms`` object.
    image_shift
        Integer lattice translation, in units of the three cell vectors,
        from the source atom to this periodic image.
    """

    source_index: int
    image_shift: ImageShift = (0, 0, 0)


@dataclass(frozen=True)
class AtomInstance:
    """One displayed atom: a periodic image of a source atom.

    Parameters
    ----------
    key
        Stable identity of this image.
    symbol
        Chemical symbol.
    fractional_position
        Fractional coordinates of this image, including ``image_shift``
        (not wrapped into the unit cell).
    position
        Cartesian position in Å.
    is_extension
        ``True`` for atoms outside the display bounds that were added only
        to terminate a bond or complete a polyhedron ligand shell.
    """

    key: AtomKey
    symbol: str
    fractional_position: Vec3
    position: Vec3
    is_extension: bool = False


@dataclass(frozen=True)
class Bond:
    """A bond between two displayed atoms.

    Each displayed bond appears once; its endpoints are stored in sorted
    :class:`AtomKey` order, so ``atom_a < atom_b``.

    Parameters
    ----------
    atom_a
        Key of the first endpoint.
    atom_b
        Key of the second endpoint.
    rule_id
        :attr:`BondRule.rule_id` of the bond rule that matched this bond.
    distance
        Bond length in Å.
    """

    atom_a: AtomKey
    atom_b: AtomKey
    rule_id: str
    distance: float


@dataclass(frozen=True)
class BondNeighbor:
    """One bond-rule-matched neighbor in a source atom's periodic environment."""

    source_index: int
    image_shift: ImageShift
    symbol: str
    rule_id: str
    distance: float


@dataclass(frozen=True)
class CoordinationPolyhedron:
    """Convex ligand hull around one displayed central atom.

    Parameters
    ----------
    center
        Key of the in-bounds central atom.
    rule_id
        :attr:`CoordinationPolyhedronRule.rule_id` of the generating rule.
    ligand_keys
        Keys of the ligand atoms, in the same order as ``vertices``.
    vertices
        Cartesian hull vertex positions in Å, including any radial
        ``expansion`` of the rule.
    faces
        Triangles as index triples into ``vertices``. Three-dimensional
        hulls use outward (counter-clockwise) winding; planar polyhedra are
        fan-triangulated.
    edges
        Sorted vertex-index pairs of the visible polyhedron edges. Edges
        between coplanar hull facets are omitted.
    dimension
        ``3`` for a solid polyhedron, ``2`` for a planar one (for example
        square-planar coordination).
    """

    center: AtomKey
    rule_id: str
    ligand_keys: tuple[AtomKey, ...]
    vertices: tuple[Vec3, ...]
    faces: tuple[tuple[int, int, int], ...]
    edges: tuple[tuple[int, int], ...]
    dimension: int


@dataclass(frozen=True)
class StructureModel:
    """ASE structure kept by composition rather than inheritance.

    Usually created with :func:`load_structure`, but any ASE ``Atoms``
    object can be wrapped directly.

    Parameters
    ----------
    atoms
        The ASE ``Atoms`` object holding symbols, positions, and cell.
    source
        Optional description of where the structure came from, such as
        the file path.
    """

    atoms: "Atoms"
    source: str | None = None

    @property
    def cell(self) -> NDArray[np.float64]:
        """The 3x3 cell matrix in Å, one lattice vector per row."""
        return np.asarray(self.atoms.cell.array, dtype=float)


@dataclass(frozen=True)
class GeometryModel:
    """Finite displayed atoms, bonds, and complete source-atom environments.

    Created by :func:`build_geometry`. The model contains no appearance
    information; styling resolves it into primitives.

    Parameters
    ----------
    structure
        The source structure.
    atoms
        Displayed atoms: all in-bounds (primary) atoms first, followed by
        extension atoms sorted by key.
    bonds
        Displayed bonds, sorted by endpoint keys and rule ID.
    adjacency
        For each entry of ``atoms``, the indices into ``bonds`` of its
        displayed bonds.
    source_environments
        For each source atom, every bond-rule-matched periodic neighbor
        before display clipping. Coordination-dependent styling uses these,
        so boundary atoms do not appear undercoordinated.
    polyhedra
        Coordination polyhedra built from the polyhedron rules.
    """

    structure: StructureModel
    atoms: tuple[AtomInstance, ...]
    bonds: tuple[Bond, ...]
    adjacency: tuple[tuple[int, ...], ...]
    source_environments: tuple[tuple[BondNeighbor, ...], ...] = ()
    polyhedra: tuple[CoordinationPolyhedron, ...] = ()

    def atom_index(self) -> dict[AtomKey, int]:
        """Return a mapping from atom keys to their indices in ``atoms``.

        Returns
        -------
        dict
            ``{key: index}`` for every displayed atom.
        """
        return {atom.key: index for index, atom in enumerate(self.atoms)}

    @property
    def primary_atoms(self) -> tuple[AtomInstance, ...]:
        """Displayed atoms inside the display bounds (not extensions)."""
        return tuple(atom for atom in self.atoms if not atom.is_extension)

    @property
    def extension_atoms(self) -> tuple[AtomInstance, ...]:
        """Atoms added outside the bounds by bond or polyhedron extension."""
        return tuple(atom for atom in self.atoms if atom.is_extension)

    def coordination(self, atom: int | AtomKey) -> int:
        """Return the number of displayed bonds of one atom.

        This counts bonds in ``bonds`` only. For the complete periodic
        coordination before clipping, use ``source_environments``.

        Parameters
        ----------
        atom
            Index into ``atoms`` or the atom's :class:`AtomKey`.

        Returns
        -------
        int
            Number of displayed bonds incident to the atom.
        """
        index = atom if isinstance(atom, int) else self.atom_index()[atom]
        return len(self.adjacency[index])
