"""Atom style and coordination-rule types shared by profiles and styling.

These classes live in a leaf module so that :mod:`atomic_povray.profile` can
hold coordination rules without importing the styling stage. They are
re-exported from :mod:`atomic_povray.styling` and :mod:`atomic_povray`.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from .model import BondNeighbor
from .primitives import Color, Finish, Material


@dataclass(frozen=True)
class AtomStyle:
    """Atom appearance with optional radius/color for element overrides.

    Used for :attr:`StyleConfig.default_atom` and the per-element entries in
    :attr:`StyleConfig.elements`. Unset (``None``) fields fall back to the
    next lower level of the atom precedence chain; see
    :meth:`StyleConfig.atom_style`. Fully resolved styles, as returned by
    :func:`resolve_atom_styles`, always have ``radius`` and ``color`` set.

    Parameters
    ----------
    radius
        Sphere radius in Å before ``atom_size_scale`` is applied. ``None``
        falls back to the profile or ASE covalent radius.
    color
        Atom color. ``None`` falls back to the profile or ASE (Jmol) color.
    material
        Complete material. When set, it overrides both ``color`` and
        ``finish`` for the atom sphere.
    finish
        Finish combined with ``color``. ``None`` uses the configured atom
        default finish.
    visible
        Whether the atom sphere is drawn. Bonds to hidden atoms are also
        omitted.
    """

    radius: float | None = None
    color: Color | None = None
    material: Material | None = None
    finish: Finish | None = None
    visible: bool = True

    def resolved_material(self, default_finish: Finish | None = None) -> Material:
        """Return the material used for this atom's sphere.

        Precedence is ``material``, then ``finish`` combined with ``color``,
        then ``default_finish`` combined with ``color``, then a plain
        :class:`Finish` combined with ``color``.

        Parameters
        ----------
        default_finish
            Fallback finish, normally :attr:`StyleConfig.atom_finish`.

        Returns
        -------
        Material
            The resolved material.

        Raises
        ------
        ValueError
            If neither ``material`` nor ``color`` is set, i.e. the style has
            not been resolved.
        """
        if self.material is not None:
            return self.material
        if self.color is None:
            raise ValueError("AtomStyle must be resolved before creating a material")
        return (self.finish or default_finish or Finish()).material(self.color)


@dataclass(frozen=True)
class AtomStyleOverride:
    """Partial atom style applied without repeating unchanged properties.

    Used by :class:`CoordinationStyleRule`, :class:`AtomSelectionRule`, and
    the source-atom and instance overrides of :class:`StyleConfig`. Every
    field left as ``None`` keeps the value of the style it is applied to.

    Parameters
    ----------
    radius
        Replacement radius in Å, before ``atom_size_scale`` is applied.
    color
        Replacement color.
    material
        Replacement complete material, overriding color and finish.
    finish
        Replacement finish, combined with the resolved color.
    visible
        Replacement visibility.
    """

    radius: float | None = None
    color: Color | None = None
    material: Material | None = None
    finish: Finish | None = None
    visible: bool | None = None

    def apply(self, style: AtomStyle) -> AtomStyle:
        """Return ``style`` with every non-``None`` field replaced.

        Parameters
        ----------
        style
            Style to modify.

        Returns
        -------
        AtomStyle
            A new style; ``style`` itself is unchanged.
        """
        changes = {
            name: value
            for name, value in (
                ("radius", self.radius),
                ("color", self.color),
                ("material", self.material),
                ("finish", self.finish),
                ("visible", self.visible),
            )
            if value is not None
        }
        return replace(style, **changes)


@dataclass(frozen=True)
class CoordinationStyleRule:
    """Apply an override to atoms with a matching bond-defined environment.

    Coordination is counted from the periodic bond environment of the source
    atom (``GeometryModel.source_environments``), so all displayed images of
    one source atom are treated alike. Rules are applied in order after the
    element style and before selection rules; later matching rules override
    earlier ones.

    Parameters
    ----------
    element
        Chemical symbol of the atoms the rule applies to.
    coordination
        Exact number of counted neighbors required for a match.
    style
        Override applied to matching atoms.
    neighbor_elements
        If given, count only neighbors with one of these chemical symbols.
        Any iterable is converted to a ``frozenset``.
    bond_rules
        If given, count only bonds produced by these bond-rule identifiers.
        Any iterable is converted to a ``frozenset``.

    Raises
    ------
    ValueError
        If ``element`` is empty or ``coordination`` is negative.
    TypeError
        If ``coordination`` is not an integer.
    """

    element: str
    coordination: int
    style: AtomStyleOverride
    neighbor_elements: frozenset[str] | None = None
    bond_rules: frozenset[str] | None = None

    def __post_init__(self) -> None:
        if not self.element:
            raise ValueError("element must not be empty")
        if isinstance(self.coordination, bool) or not isinstance(
            self.coordination, int
        ):
            raise TypeError("coordination must be an integer")
        if self.coordination < 0:
            raise ValueError("coordination must be non-negative")
        if self.neighbor_elements is not None:
            object.__setattr__(
                self, "neighbor_elements", frozenset(self.neighbor_elements)
            )
        if self.bond_rules is not None:
            object.__setattr__(self, "bond_rules", frozenset(self.bond_rules))

    def matches(self, neighbors: Iterable[BondNeighbor]) -> bool:
        """Return whether a neighbor environment satisfies this rule.

        The element of the central atom is not checked here.

        Parameters
        ----------
        neighbors
            Bond neighbors of one source atom.

        Returns
        -------
        bool
            True if the number of neighbors passing the ``neighbor_elements``
            and ``bond_rules`` filters equals ``coordination``.
        """
        count = sum(
            1
            for neighbor in neighbors
            if (
                self.neighbor_elements is None
                or neighbor.symbol in self.neighbor_elements
            )
            and (
                self.bond_rules is None
                or neighbor.rule_id in self.bond_rules
            )
        )
        return count == self.coordination
