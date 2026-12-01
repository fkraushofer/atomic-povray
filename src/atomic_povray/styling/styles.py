"""Convert structural geometry to generic render primitives."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from math import exp, isfinite
from numbers import Real
from typing import TYPE_CHECKING, Literal, TypeAlias

import numpy as np

from .._defaults import DEFAULT_BOND_RADIUS
from ..defaults import (
    DEFAULT_HYDROGEN_BOND_RULE_ID,
    default_atom_color,
    default_atom_radius,
)
from ..model import AtomKey, BondNeighbor, GeometryModel, Vec3
from ..profile import DEFAULT_PROFILE, AtomicPovrayProfile
from ..primitives import (
    Color,
    CylinderPrimitive,
    Finish,
    Material,
    Primitive,
    SpherePrimitive,
    TriangleMeshPrimitive,
)

if TYPE_CHECKING:
    from ase import Atoms


AtomSelection: TypeAlias = int | Sequence[int] | np.ndarray
AtomSelector: TypeAlias = Callable[["Atoms"], AtomSelection]


@dataclass(frozen=True)
class DepthShading:
    """Fade primitive colors along a Cartesian direction.

    ``origin`` is the onset plane and ``direction`` points toward increasing
    fade. At ``decay_length`` beyond that plane, the original color contributes
    1/e. Points before the plane retain their original material. Directional
    lighting and highlights fade faster than color so distant primitives
    flatten into ``target``. Alpha is preserved unless ``shade_alpha`` is true.

    Shading is applied by :func:`apply_styles` after all primitives have been
    created. Spheres are shaded at their center, cylinders at their midpoint,
    and triangle meshes at their reference position (the polyhedron center
    atom) or, failing that, their vertex centroid.

    Parameters
    ----------
    origin
        Cartesian point on the onset plane, in Å.
    direction
        Non-zero Cartesian vector normal to the onset plane, pointing toward
        increasing fade. It does not need to be normalized.
    decay_length
        Positive distance in Å beyond the onset plane at which the original
        color fraction has decayed to 1/e.
    target
        Color that distant primitives fade toward, typically the background.
    shade_alpha
        If true, also blend ``filter`` and ``transmit`` toward ``target``;
        otherwise the original transparency is kept.

    Raises
    ------
    ValueError
        If ``origin`` or ``direction`` is not a finite three-vector,
        ``direction`` is zero, or ``decay_length`` is not positive and finite.
    """

    origin: Vec3
    direction: Vec3
    decay_length: float
    target: Color
    shade_alpha: bool = False

    def __post_init__(self) -> None:
        origin = np.asarray(self.origin, dtype=float)
        direction = np.asarray(self.direction, dtype=float)
        if origin.shape != (3,) or not np.isfinite(origin).all():
            raise ValueError("origin must be a finite three-vector")
        if direction.shape != (3,) or not np.isfinite(direction).all():
            raise ValueError("direction must be a finite three-vector")
        if np.linalg.norm(direction) == 0:
            raise ValueError("direction must be non-zero")
        if not np.isfinite(self.decay_length) or self.decay_length <= 0:
            raise ValueError("decay_length must be positive and finite")

    def factor_at(self, position: Vec3) -> float:
        """Return the surviving foreground fraction at ``position``.

        Parameters
        ----------
        position
            Cartesian point in Å.

        Returns
        -------
        float
            ``exp(-depth / decay_length)``, where ``depth`` is the distance
            beyond the onset plane along ``direction``. Points on or before
            the plane return 1.
        """
        direction = np.asarray(self.direction, dtype=float)
        axis = direction / np.linalg.norm(direction)
        depth = max(
            0.0,
            float(np.dot(np.asarray(position, dtype=float) - self.origin, axis)),
        )
        return exp(-depth / self.decay_length)

    def color_at(self, color: Color, position: Vec3) -> Color:
        """Return ``color`` exponentially blended toward the target color.

        Parameters
        ----------
        color
            Original color.
        position
            Cartesian point in Å at which to evaluate the fade.

        Returns
        -------
        Color
            Linear blend of ``color`` and ``target`` weighted by
            :meth:`factor_at`. ``filter`` and ``transmit`` are blended only
            when ``shade_alpha`` is true.
        """

        original_fraction = self.factor_at(position)
        target_fraction = 1.0 - original_fraction
        return Color(
            red=original_fraction * color.red + target_fraction * self.target.red,
            green=(
                original_fraction * color.green
                + target_fraction * self.target.green
            ),
            blue=(
                original_fraction * color.blue
                + target_fraction * self.target.blue
            ),
            filter=(
                original_fraction * color.filter
                + target_fraction * self.target.filter
                if self.shade_alpha
                else color.filter
            ),
            transmit=(
                original_fraction * color.transmit
                + target_fraction * self.target.transmit
                if self.shade_alpha
                else color.transmit
            ),
        )

    def material_at(self, material: Material, position: Vec3) -> Material:
        """Fade a material using the legacy fog-like finish response.

        The color is blended as in :meth:`color_at`. With ``f`` the factor
        from :meth:`factor_at`, ``ambient``, ``diffuse``, and ``phong`` are
        scaled by ``f**2``, ``specular`` by ``f**3``, and ``emission`` becomes
        ``emission * f**2 + (1 - f**2)`` so that distant primitives appear
        flat in the target color.

        Parameters
        ----------
        material
            Original material.
        position
            Cartesian point in Å at which to evaluate the fade.

        Returns
        -------
        Material
            A copy of ``material`` with faded color and finish coefficients.
        """

        factor = self.factor_at(position)
        factor_squared = factor * factor
        return replace(
            material,
            color=self.color_at(material.color, position),
            # Suppress lighting and flatten the primitive with emission, which
            # unlike ambient is not scaled by the scene's ambient_light.
            ambient=material.ambient * factor_squared,
            emission=(
                material.emission * factor_squared + (1.0 - factor_squared)
            ),
            diffuse=material.diffuse * factor_squared,
            phong=material.phong * factor_squared,
            specular=material.specular * factor_squared * factor,
        )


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


@dataclass(frozen=True)
class AtomSelectionRule:
    """Apply an override to source atoms selected from the original ASE Atoms.

    The selector is evaluated once per :func:`resolve_atom_styles` call on
    the input structure, and the override applies to every displayed image
    of each selected source atom. Selection rules are applied in order after
    coordination rules and before source-atom and instance overrides.

    Parameters
    ----------
    selector
        Callable receiving the source ``ase.Atoms`` and returning an integer
        index, a one-dimensional sequence or array of integer indices, or a
        one-dimensional Boolean mask with one entry per source atom.
    style
        Override applied to the selected atoms.

    Raises
    ------
    TypeError
        If ``selector`` is not callable.
    """

    selector: AtomSelector
    style: AtomStyleOverride

    def __post_init__(self) -> None:
        if not callable(self.selector):
            raise TypeError("selector must be callable")


@dataclass(frozen=True)
class BondStyle:
    """Appearance of the bonds produced by one bond rule.

    Assigned per bond-rule identifier in :attr:`StyleConfig.bonds` or used as
    :attr:`StyleConfig.default_bond`. Bonds are drawn only when both end
    atoms are visible.

    Parameters
    ----------
    radius
        Cylinder radius (or dot-sphere radius for dotted bonds) in Å, before
        ``bond_size_scale`` is applied.
    color
        Uniform bond color. ``None`` uses the resolved atom colors.
    material
        Complete material, overriding color, finish, and template.
    finish
        Finish combined with the bond color, taking precedence over
        ``material_template`` and the default bond finish.
    material_template
        Legacy alternative to ``finish``: a material whose color is replaced
        by the bond color. Prefer ``finish`` in new code.
    split_by_atom_color
        For solid bonds without ``color`` or ``material``, split the cylinder
        into two halves colored like the adjacent atoms. The split lies
        midway between the two atom surfaces. If false, the first atom's
        color is used for the whole bond.
    style
        ``"solid"`` draws a cylinder between the atom centers. ``"dashed"``
        draws ``segments`` cylinders evenly spaced between the atom
        surfaces. ``"dotted"`` draws ``segments`` spheres of ``radius``
        between the atom surfaces. Dashed and dotted bonds use a single
        material based on ``color`` or the first atom's color.
    segments
        Number of dashes or dots; ignored for solid bonds.

    Raises
    ------
    ValueError
        If ``style`` is not one of the supported values or ``segments`` is
        less than 1.
    TypeError
        If ``segments`` is not an integer.
    """

    radius: float = DEFAULT_BOND_RADIUS
    color: Color | None = None
    material: Material | None = None
    finish: Finish | None = None
    material_template: Material | None = None
    split_by_atom_color: bool = True
    style: Literal["solid", "dashed", "dotted"] = "solid"
    segments: int = 4

    def __post_init__(self) -> None:
        if self.style not in ("solid", "dashed", "dotted"):
            raise ValueError("style must be 'solid', 'dashed', or 'dotted'")
        if isinstance(self.segments, bool) or not isinstance(self.segments, int):
            raise TypeError("segments must be an integer")
        if self.segments < 1:
            raise ValueError("segments must be at least 1")

    def material_for(
        self,
        fallback: Color,
        default_finish: Finish | None = None,
    ) -> Material:
        """Return the bond material for one bond segment.

        Precedence is ``material``, then ``finish``, then
        ``material_template``, then ``default_finish`` (or a plain
        :class:`Finish`). Except for a full ``material``, the color is
        ``color`` if set and ``fallback`` otherwise.

        Parameters
        ----------
        fallback
            Color used when ``color`` is unset, normally an atom color.
        default_finish
            Fallback finish, normally :attr:`StyleConfig.bond_finish`.

        Returns
        -------
        Material
            The resolved material.
        """
        if self.material is not None:
            return self.material
        if self.finish is not None:
            return self.finish.material(self.color or fallback)
        if self.material_template is not None:
            return replace(
                self.material_template,
                color=self.color or fallback,
            )
        return (default_finish or Finish()).material(self.color or fallback)


@dataclass(frozen=True)
class PolyhedronEdgeStyle:
    """Appearance of the cylinders drawn along polyhedron edges.

    Parameters
    ----------
    visible
        Whether edges are drawn. Edges are hidden by default.
    radius
        Edge cylinder radius in Å. It is not scaled by ``bond_size_scale``.
    color
        Edge color. ``None`` uses the color of the polyhedron face material,
        including its transparency.
    material
        Complete material, overriding ``color`` and ``finish``.
    finish
        Finish combined with the edge color. ``None`` uses the polyhedron
        default finish.

    Raises
    ------
    ValueError
        If ``radius`` is not positive and finite.
    """

    visible: bool = False
    radius: float = 0.025
    color: Color | None = None
    material: Material | None = None
    finish: Finish | None = None

    def __post_init__(self) -> None:
        if not isfinite(self.radius) or self.radius <= 0:
            raise ValueError("Polyhedron edge radius must be positive and finite")

    def material_for(self, fallback: Color, default_finish: Finish) -> Material:
        """Return the edge material.

        Parameters
        ----------
        fallback
            Color used when ``color`` is unset, normally the polyhedron
            face color.
        default_finish
            Finish used when ``finish`` is unset, normally
            :attr:`StyleConfig.polyhedron_finish`.

        Returns
        -------
        Material
            ``material`` if set, otherwise the finish combined with the
            color.
        """
        if self.material is not None:
            return self.material
        return (self.finish or default_finish).material(self.color or fallback)


@dataclass(frozen=True)
class PolyhedronStyle:
    """Appearance of the coordination polyhedra produced by one rule.

    Assigned per polyhedron-rule identifier in :attr:`StyleConfig.polyhedra`
    or used as :attr:`StyleConfig.default_polyhedron`. Polyhedra are drawn
    only when :attr:`StyleConfig.draw_polyhedra` is true.

    Parameters
    ----------
    visible
        Whether polyhedra using this style are drawn.
    color
        Face color. ``None`` uses the resolved color of the center atom.
    material
        Complete material, overriding color, transparency, and finish.
    finish
        Finish combined with the face color. ``None`` uses the polyhedron
        default finish.
    filter
        Filter (tinted transmission) in ``[0, 1]`` replacing that of the
        face color. ``None`` keeps it.
    transmit
        Transmit (neutral transmission) in ``[0, 1]`` replacing that of the
        face color. ``None`` keeps it.
    alpha
        Opacity alias for ``1 - transmit``, in ``[0, 1]``. Mutually
        exclusive with ``transmit``.
    edges
        Style of the polyhedron edge cylinders.

    Raises
    ------
    ValueError
        If both ``alpha`` and ``transmit`` are given, or any transparency
        component lies outside ``[0, 1]``.
    """

    visible: bool = True
    color: Color | None = None
    material: Material | None = None
    finish: Finish | None = None
    filter: float | None = None
    transmit: float | None = None
    alpha: float | None = None
    edges: PolyhedronEdgeStyle = PolyhedronEdgeStyle()

    def __post_init__(self) -> None:
        if self.alpha is not None and self.transmit is not None:
            raise ValueError("alpha and transmit are aliases; pass only one")
        for name, value in (
            ("filter", self.filter),
            ("transmit", self.transmit),
            ("alpha", self.alpha),
        ):
            if value is not None and not 0 <= value <= 1:
                raise ValueError(f"Polyhedron {name} must lie between 0 and 1")

    def material_for(self, fallback: Color, default_finish: Finish) -> Material:
        """Return the face material.

        Parameters
        ----------
        fallback
            Color used when ``color`` is unset, normally the center-atom
            color.
        default_finish
            Finish used when ``finish`` is unset, normally
            :attr:`StyleConfig.polyhedron_finish`.

        Returns
        -------
        Material
            ``material`` if set, otherwise the finish combined with the
            color after applying ``filter``, ``transmit``, or ``alpha``.
        """
        if self.material is not None:
            return self.material
        color = self.color or fallback
        if self.filter is not None or self.transmit is not None or self.alpha is not None:
            transmit = self.transmit
            if self.alpha is not None:
                transmit = 1.0 - self.alpha
            color = Color(
                color.red,
                color.green,
                color.blue,
                filter=color.filter if self.filter is None else self.filter,
                transmit=color.transmit if transmit is None else transmit,
            )
        return (self.finish or default_finish).material(color)


@dataclass(frozen=True)
class PolyhedronStyleOverride:
    """Partial polyhedron style keyed by center atom.

    Used in :attr:`StyleConfig.polyhedron_source_overrides` and
    :attr:`StyleConfig.polyhedron_instance_overrides`. Every field left as
    ``None`` keeps the value of the style it is applied to.

    Parameters
    ----------
    visible
        Replacement visibility.
    color
        Replacement face color.
    material
        Replacement complete material.
    finish
        Replacement finish.
    filter
        Replacement filter in ``[0, 1]``.
    transmit
        Replacement transmit in ``[0, 1]``; clears an inherited ``alpha``.
    alpha
        Replacement opacity (``1 - transmit``) in ``[0, 1]``; clears an
        inherited ``transmit``. Mutually exclusive with ``transmit``.
    edges
        Replacement edge style (replaced as a whole).

    Raises
    ------
    ValueError
        If both ``alpha`` and ``transmit`` are given, or any transparency
        component lies outside ``[0, 1]``.
    """

    visible: bool | None = None
    color: Color | None = None
    material: Material | None = None
    finish: Finish | None = None
    filter: float | None = None
    transmit: float | None = None
    alpha: float | None = None
    edges: PolyhedronEdgeStyle | None = None

    def __post_init__(self) -> None:
        if self.alpha is not None and self.transmit is not None:
            raise ValueError("alpha and transmit are aliases; pass only one")
        for name, value in (
            ("filter", self.filter),
            ("transmit", self.transmit),
            ("alpha", self.alpha),
        ):
            if value is not None and not 0 <= value <= 1:
                raise ValueError(f"Polyhedron {name} must lie between 0 and 1")

    def apply(self, style: PolyhedronStyle) -> PolyhedronStyle:
        """Return ``style`` with every non-``None`` field replaced.

        Parameters
        ----------
        style
            Style to modify.

        Returns
        -------
        PolyhedronStyle
            A new style; ``style`` itself is unchanged.
        """
        changes = {
                name: value
                for name, value in (
                    ("visible", self.visible),
                    ("color", self.color),
                    ("material", self.material),
                    ("finish", self.finish),
                    ("filter", self.filter),
                    ("transmit", self.transmit),
                    ("alpha", self.alpha),
                    ("edges", self.edges),
                )
                if value is not None
            }
        if self.alpha is not None:
            changes["transmit"] = None
        elif self.transmit is not None:
            changes["alpha"] = None
        return replace(style, **changes)


@dataclass(frozen=True)
class StyleConfig:
    """Complete rule set that maps structural geometry to render primitives.

    Unset (``None``) fields are filled from ``profile`` and the selected
    preset during initialization, so after construction ``preset_style``,
    ``atom_size_scale``, ``bond_size_scale``, ``draw_bonds``,
    ``draw_polyhedra``, ``default_bond``, ``default_polyhedron``, the three
    per-type default finishes, and ``profile`` are always set.

    Atom appearance is resolved by :func:`resolve_atom_styles` in this
    order, later levels overriding earlier ones: global and element defaults
    (:meth:`atom_style`), ``coordination_rules``, ``selection_rules``,
    ``source_atom_overrides``, ``atom_instance_overrides``. The effective
    ``atom_size_scale`` is applied last.

    Parameters
    ----------
    preset_style
        Representation preset: ``"ball_and_stick"``, ``"space_filling"``,
        or ``"polyhedral"``. ``None`` uses the profile's preset. It selects
        the default atom size scale and the defaults of ``draw_bonds`` and
        ``draw_polyhedra``.
    atom_size_scale
        Factor applied to all resolved atom radii. An explicit value wins;
        otherwise a supplied ``profile``'s ``atom_size_scale`` is used;
        otherwise the preset's scale.
    bond_size_scale
        Factor applied to bond radii. ``None`` uses the profile value.
    draw_atoms
        Whether atom spheres are drawn.
    draw_bonds
        Whether bonds are drawn. ``None`` enables bonds for the
        ``"ball_and_stick"`` and ``"polyhedral"`` presets.
    draw_polyhedra
        Global switch for polyhedron drawing. ``None`` enables polyhedra only
        for the ``"polyhedral"`` preset. Individual polyhedra may still be
        hidden through their styles.
    elements
        Per-element :class:`AtomStyle` keyed by chemical symbol.
    bonds
        Per-bond-rule :class:`BondStyle` keyed by bond-rule identifier.
    polyhedra
        Per-polyhedron-rule :class:`PolyhedronStyle` keyed by rule
        identifier.
    coordination_rules
        :class:`CoordinationStyleRule` overrides, applied in order.
    selection_rules
        :class:`AtomSelectionRule` overrides, applied in order.
    source_atom_overrides
        :class:`AtomStyleOverride` keyed by source-atom index; applies to
        all displayed images of that atom.
    atom_instance_overrides
        :class:`AtomStyleOverride` keyed by displayed atom identity
        ``AtomKey(source_index, lattice_shift)``; applied last.
    polyhedron_source_overrides
        :class:`PolyhedronStyleOverride` keyed by the source index of the
        polyhedron center atom.
    polyhedron_instance_overrides
        :class:`PolyhedronStyleOverride` keyed by the displayed center atom
        ``AtomKey``; applied after the source override.
    default_atom
        Global :class:`AtomStyle` used where an element style leaves a field
        unset.
    default_bond
        :class:`BondStyle` for bond rules without an entry in ``bonds``.
        ``None`` creates one with the profile bond radius.
    default_polyhedron
        :class:`PolyhedronStyle` for polyhedron rules without an entry in
        ``polyhedra``. ``None`` creates one with the profile ``filter`` and
        ``transmit``.
    default_atom_finish
        Default finish for atoms. ``None`` uses the profile atom finish.
    default_bond_finish
        Default finish for bonds. ``None`` uses the profile bond finish.
    default_polyhedron_finish
        Default finish for polyhedra and their edges. ``None`` uses the
        profile polyhedron finish.
    default_finish
        Legacy shared finish. If set, it replaces all three per-type default
        finishes.
    depth_shading
        Optional :class:`DepthShading` applied to all generated primitives.
    profile
        :class:`AtomicPovrayProfile` supplying defaults. ``None`` uses the
        built-in default profile.

    Raises
    ------
    ValueError
        If the effective ``preset_style`` is unknown, or a size scale is not
        positive and finite.
    TypeError
        If a size scale is not a real number.
    """

    preset_style: Literal[
        "ball_and_stick", "space_filling", "polyhedral"
    ] | None = None
    atom_size_scale: float | None = None
    bond_size_scale: float | None = None
    draw_atoms: bool = True
    draw_bonds: bool | None = None
    draw_polyhedra: bool | None = None
    elements: dict[str, AtomStyle] = field(default_factory=dict)
    bonds: dict[str, BondStyle] = field(default_factory=dict)
    polyhedra: dict[str, PolyhedronStyle] = field(default_factory=dict)
    coordination_rules: tuple[CoordinationStyleRule, ...] = ()
    selection_rules: tuple[AtomSelectionRule, ...] = ()
    source_atom_overrides: dict[int, AtomStyleOverride] = field(
        default_factory=dict
    )
    atom_instance_overrides: dict[AtomKey, AtomStyleOverride] = field(
        default_factory=dict
    )
    polyhedron_source_overrides: dict[int, PolyhedronStyleOverride] = field(
        default_factory=dict
    )
    polyhedron_instance_overrides: dict[AtomKey, PolyhedronStyleOverride] = field(
        default_factory=dict
    )
    default_atom: AtomStyle = AtomStyle()
    default_bond: BondStyle | None = None
    default_polyhedron: PolyhedronStyle | None = None
    default_atom_finish: Finish | None = None
    default_bond_finish: Finish | None = None
    default_polyhedron_finish: Finish | None = None
    default_finish: Finish | None = None
    depth_shading: DepthShading | None = None
    profile: AtomicPovrayProfile | None = None

    def __post_init__(self) -> None:
        profile = self.profile
        profile_was_supplied = profile is not None
        if profile is None:
            profile = DEFAULT_PROFILE
            object.__setattr__(self, "profile", profile)
        profile_defaults = profile.style
        preset_style = self.preset_style or profile_defaults.preset_style
        try:
            preset_scale = profile_defaults.preset_atom_size_scales[preset_style]
        except KeyError:
            raise ValueError(
                "preset_style must be 'ball_and_stick', 'space_filling', or "
                "'polyhedral'"
            ) from None

        bond_scale = (
            profile_defaults.bond_size_scale
            if self.bond_size_scale is None
            else self.bond_size_scale
        )
        atom_scale = self.atom_size_scale
        if atom_scale is None:
            atom_scale = (
                profile_defaults.atom_size_scale
                if profile_was_supplied
                else preset_scale
            )
        self._validate_size_scale("atom_size_scale", atom_scale)
        self._validate_size_scale("bond_size_scale", bond_scale)
        object.__setattr__(self, "preset_style", preset_style)
        object.__setattr__(self, "atom_size_scale", float(atom_scale))
        object.__setattr__(self, "bond_size_scale", float(bond_scale))
        if self.default_bond is None:
            object.__setattr__(
                self, "default_bond", BondStyle(radius=profile_defaults.bond_radius)
            )
        if self.default_polyhedron is None:
            object.__setattr__(
                self,
                "default_polyhedron",
                PolyhedronStyle(
                    filter=profile_defaults.polyhedron_filter,
                    transmit=profile_defaults.polyhedron_transmit,
                ),
            )
        for name, value in (
            ("default_atom_finish", profile_defaults.atom_finish),
            ("default_bond_finish", profile_defaults.bond_finish),
            ("default_polyhedron_finish", profile_defaults.polyhedron_finish),
        ):
            if getattr(self, name) is None:
                object.__setattr__(self, name, value)
        if self.draw_bonds is None:
            object.__setattr__(
                self,
                "draw_bonds",
                preset_style in ("ball_and_stick", "polyhedral"),
            )
        if self.draw_polyhedra is None:
            object.__setattr__(
                self,
                "draw_polyhedra",
                preset_style == "polyhedral",
            )

    @staticmethod
    def _validate_size_scale(name: str, scale: float) -> None:
        if isinstance(scale, bool) or not isinstance(scale, Real):
            raise TypeError(f"{name} must be a real number")
        if not isfinite(scale) or scale <= 0:
            raise ValueError(f"{name} must be positive and finite")

    @property
    def atom_finish(self) -> Finish:
        """Return the atom finish, honoring the legacy shared override.

        This is ``default_finish`` if set, otherwise
        ``default_atom_finish``.
        """

        return self.default_finish or self.default_atom_finish  # type: ignore[return-value]

    @property
    def bond_finish(self) -> Finish:
        """Return the bond finish, honoring the legacy shared override.

        This is ``default_finish`` if set, otherwise
        ``default_bond_finish``.
        """

        return self.default_finish or self.default_bond_finish  # type: ignore[return-value]

    @property
    def polyhedron_finish(self) -> Finish:
        """Return the polyhedron finish, honoring the legacy shared override.

        This is ``default_finish`` if set, otherwise
        ``default_polyhedron_finish``.
        """
        return self.default_finish or self.default_polyhedron_finish  # type: ignore[return-value]

    def atom_style(self, symbol: str) -> AtomStyle:
        """Resolve built-in, global, and element radius/color defaults.

        For ``radius`` and ``color`` the first set value is taken from the
        ``elements`` entry, ``default_atom``, the profile's element
        override, and finally the ASE covalent radius or Jmol color.
        ``material`` and ``finish`` come from the ``elements`` entry or
        ``default_atom``. ``visible`` comes from the ``elements`` entry if
        one exists, otherwise from ``default_atom``. Rules, overrides, and
        ``atom_size_scale`` are not applied here.

        Parameters
        ----------
        symbol
            Chemical symbol.

        Returns
        -------
        AtomStyle
            Element-level style with ``radius`` and ``color`` set.
        """

        element = self.elements.get(symbol)
        global_default = self.default_atom
        profile_element = self.profile.style.element_overrides.get(symbol)
        return AtomStyle(
            radius=(
                element.radius
                if element is not None and element.radius is not None
                else global_default.radius
                if global_default.radius is not None
                else profile_element.radius
                if profile_element is not None and profile_element.radius is not None
                else default_atom_radius(symbol)
            ),
            color=(
                element.color
                if element is not None and element.color is not None
                else global_default.color
                if global_default.color is not None
                else profile_element.color
                if profile_element is not None and profile_element.color is not None
                else default_atom_color(symbol)
            ),
            material=(
                element.material
                if element is not None and element.material is not None
                else global_default.material
            ),
            finish=(
                element.finish
                if element is not None and element.finish is not None
                else global_default.finish
            ),
            visible=element.visible if element is not None else global_default.visible,
        )

    def bond_style(self, rule_id: str) -> BondStyle:
        """Return the bond style for a bond rule.

        An entry in ``bonds`` is returned as is, except that it inherits
        ``default_bond.color`` when it sets neither ``color`` nor
        ``material``. The built-in hydrogen-bond rule without an entry gets
        the profile's hydrogen-bond radius, line style, and segment count,
        and ``default_bond.color`` or the profile's hydrogen-bond color.
        Any other rule uses ``default_bond``. ``bond_size_scale`` is not
        applied here.

        Parameters
        ----------
        rule_id
            Bond-rule identifier.

        Returns
        -------
        BondStyle
            The unscaled bond style.
        """
        if rule_id in self.bonds:
            style = self.bonds[rule_id]
            default_bond = self.default_bond
            assert default_bond is not None
            if (
                style.color is None
                and style.material is None
                and default_bond.color is not None
            ):
                style = replace(style, color=default_bond.color)
            return style
        if rule_id == DEFAULT_HYDROGEN_BOND_RULE_ID:
            defaults = self.profile.style
            default_bond = self.default_bond
            assert default_bond is not None
            return BondStyle(
                radius=defaults.hydrogen_bond_radius,
                color=default_bond.color or defaults.hydrogen_bond_color,
                style=defaults.hydrogen_bond_line_style,
                segments=defaults.hydrogen_bond_segments,
            )
        return self.default_bond  # type: ignore[return-value]

    def polyhedron_style(
        self, rule_id: str, center: AtomKey
    ) -> PolyhedronStyle:
        """Return the polyhedron style for one displayed polyhedron.

        Starts from the ``polyhedra`` entry for ``rule_id`` (or
        ``default_polyhedron``), then applies the source override and the
        instance override for ``center``.

        Parameters
        ----------
        rule_id
            Polyhedron-rule identifier.
        center
            Identity of the displayed center atom.

        Returns
        -------
        PolyhedronStyle
            The resolved polyhedron style.
        """
        style = self.polyhedra.get(rule_id, self.default_polyhedron)
        source_override = self.polyhedron_source_overrides.get(center.source_index)
        if source_override is not None:
            style = source_override.apply(style)
        instance_override = self.polyhedron_instance_overrides.get(center)
        if instance_override is not None:
            style = instance_override.apply(style)
        return style


@dataclass(frozen=True)
class StyledGeometry:
    """Result of :func:`apply_styles`.

    Parameters
    ----------
    geometry
        The unmodified input geometry.
    primitives
        Generated render primitives in drawing order: bonds, polyhedron
        meshes with their edges, then atom spheres.
    atom_styles
        Fully resolved, size-scaled :class:`AtomStyle` for every displayed
        atom, keyed by ``AtomKey``.
    """

    geometry: GeometryModel
    primitives: tuple[Primitive, ...]
    atom_styles: dict[AtomKey, AtomStyle] = field(default_factory=dict)


def _selected_source_indices(
    selection: AtomSelection,
    atom_count: int,
) -> frozenset[int]:
    if isinstance(selection, (int, np.integer)) and not isinstance(selection, bool):
        values = np.asarray([selection])
    else:
        values = np.asarray(selection)

    if values.dtype.kind == "b":
        if values.shape != (atom_count,):
            raise ValueError(
                "Boolean atom selector masks must have shape "
                f"({atom_count},), got {values.shape}"
            )
        return frozenset(int(index) for index in np.flatnonzero(values))

    if values.size == 0:
        return frozenset()
    if values.ndim != 1 or values.dtype.kind not in "iu":
        raise TypeError(
            "Atom selectors must return an integer index, a one-dimensional "
            "integer sequence, or a one-dimensional Boolean mask"
        )
    if np.any(values < 0) or np.any(values >= atom_count):
        raise IndexError(
            f"Atom selector indices must lie between 0 and {atom_count - 1}"
        )
    return frozenset(int(value) for value in values)


def resolve_atom_styles(
    geometry: GeometryModel,
    styles: StyleConfig,
) -> dict[AtomKey, AtomStyle]:
    """Resolve atom styles in documented order before creating primitives.

    For each displayed atom, start from :meth:`StyleConfig.atom_style` and
    apply, in order, matching coordination rules, selection rules, the
    source-atom override, and the instance override. Finally, multiply the
    radius by :attr:`StyleConfig.atom_size_scale`.

    Parameters
    ----------
    geometry
        Geometry whose displayed atoms are styled.
    styles
        Style configuration.

    Returns
    -------
    dict
        Resolved :class:`AtomStyle` keyed by displayed ``AtomKey``.

    Raises
    ------
    ValueError
        If a selection rule returns a Boolean mask of the wrong length.
    TypeError
        If a selection rule returns something other than an integer, a
        one-dimensional integer sequence, or a one-dimensional Boolean mask.
    IndexError
        If a selection rule returns an out-of-range index.
    """

    source_count = len(geometry.structure.atoms)
    selections = tuple(
        _selected_source_indices(
            rule.selector(geometry.structure.atoms),
            source_count,
        )
        for rule in styles.selection_rules
    )
    environments = (
        geometry.source_environments
        if geometry.source_environments
        else tuple(() for _ in range(source_count))
    )

    resolved: dict[AtomKey, AtomStyle] = {}
    for atom in geometry.atoms:
        style = styles.atom_style(atom.symbol)
        source_index = atom.key.source_index

        for rule in styles.coordination_rules:
            if (
                atom.symbol == rule.element
                and rule.matches(environments[source_index])
            ):
                style = rule.style.apply(style)

        for rule, selected in zip(styles.selection_rules, selections):
            if source_index in selected:
                style = rule.style.apply(style)

        source_override = styles.source_atom_overrides.get(source_index)
        if source_override is not None:
            style = source_override.apply(style)

        instance_override = styles.atom_instance_overrides.get(atom.key)
        if instance_override is not None:
            style = instance_override.apply(style)

        resolved[atom.key] = replace(
            style,
            radius=style.radius * styles.atom_size_scale,
        )
    return resolved


def _primitive_position(primitive: Primitive) -> Vec3 | None:
    if isinstance(primitive, SpherePrimitive):
        return primitive.center
    if isinstance(primitive, CylinderPrimitive):
        return tuple(
            float((start + end) / 2)
            for start, end in zip(primitive.start, primitive.end)
        )
    if isinstance(primitive, TriangleMeshPrimitive) and primitive.vertices:
        if primitive.reference_position is not None:
            return primitive.reference_position
        return tuple(
            float(value)
            for value in np.mean(np.asarray(primitive.vertices, dtype=float), axis=0)
        )
    return None


def _apply_depth_shading(
    primitives: list[Primitive],
    shading: DepthShading | None,
) -> None:
    if shading is None:
        return
    for index, primitive in enumerate(primitives):
        position = _primitive_position(primitive)
        if position is None:
            continue
        material = shading.material_at(primitive.material, position)
        primitives[index] = replace(primitive, material=material)


def _bond_spans(
    start: Vec3,
    end: Vec3,
    style_a: AtomStyle,
    style_b: AtomStyle,
    bond_style: BondStyle,
) -> tuple[tuple[np.ndarray, np.ndarray], ...]:
    position_a = np.asarray(start, dtype=float)
    position_b = np.asarray(end, dtype=float)
    if bond_style.style == "solid":
        return ((position_a, position_b),)

    vector = position_b - position_a
    length = float(np.linalg.norm(vector))
    visible_length = length - style_a.radius - style_b.radius
    if length == 0.0 or visible_length <= 0.0:
        return ()

    direction = vector / length
    visible_start = position_a + style_a.radius * direction
    dash_length = visible_length / (2 * bond_style.segments - 1)
    return tuple(
        (
            visible_start + 2 * index * dash_length * direction,
            visible_start + (2 * index + 1) * dash_length * direction,
        )
        for index in range(bond_style.segments)
    )


def _dotted_bond_primitives(
    start: Vec3,
    end: Vec3,
    style_a: AtomStyle,
    style_b: AtomStyle,
    bond_style: BondStyle,
    default_finish: Finish,
) -> tuple[SpherePrimitive, ...]:
    position_a = np.asarray(start, dtype=float)
    position_b = np.asarray(end, dtype=float)
    vector = position_b - position_a
    length = float(np.linalg.norm(vector))
    if length == 0.0:
        return ()

    first_distance = style_a.radius + bond_style.radius
    last_distance = length - style_b.radius - bond_style.radius
    if first_distance > last_distance:
        return ()

    if bond_style.segments == 1:
        distances = np.asarray([(first_distance + last_distance) / 2])
    else:
        distances = np.linspace(
            first_distance,
            last_distance,
            bond_style.segments,
        )

    direction = vector / length
    material = bond_style.material_for(style_a.color, default_finish)
    return tuple(
        SpherePrimitive(
            tuple(float(value) for value in position_a + distance * direction),
            bond_style.radius,
            material,
        )
        for distance in distances
    )


def _bond_primitives(
    start: Vec3,
    end: Vec3,
    style_a: AtomStyle,
    style_b: AtomStyle,
    bond_style: BondStyle,
    default_finish: Finish,
) -> tuple[Primitive, ...]:
    if bond_style.style == "dotted":
        return _dotted_bond_primitives(
            start,
            end,
            style_a,
            style_b,
            bond_style,
            default_finish,
        )

    spans = _bond_spans(start, end, style_a, style_b, bond_style)
    if (
        bond_style.style == "dashed"
        or bond_style.color is not None
        or bond_style.material is not None
        or not bond_style.split_by_atom_color
    ):
        material = bond_style.material_for(style_a.color, default_finish)
        return tuple(
            CylinderPrimitive(
                tuple(float(value) for value in span_start),
                tuple(float(value) for value in span_end),
                bond_style.radius,
                material,
            )
            for span_start, span_end in spans
        )

    position_a = np.asarray(start, dtype=float)
    position_b = np.asarray(end, dtype=float)
    length = float(np.linalg.norm(position_b - position_a))
    if length == 0.0:
        return ()
    split_fraction = (length + style_a.radius - style_b.radius) / (2 * length)
    split_fraction = float(np.clip(split_fraction, 0.0, 1.0))
    split_point = position_a + split_fraction * (position_b - position_a)
    direction = (position_b - position_a) / length
    split_coordinate = float(np.dot(split_point - position_a, direction))

    primitives: list[CylinderPrimitive] = []
    material_a = bond_style.material_for(style_a.color, default_finish)
    material_b = bond_style.material_for(style_b.color, default_finish)
    for span_start, span_end in spans:
        start_coordinate = float(np.dot(span_start - position_a, direction))
        end_coordinate = float(np.dot(span_end - position_a, direction))
        if start_coordinate < split_coordinate:
            piece_end = (
                span_end if end_coordinate <= split_coordinate else split_point
            )
            primitives.append(
                CylinderPrimitive(
                    tuple(float(value) for value in span_start),
                    tuple(float(value) for value in piece_end),
                    bond_style.radius,
                    material_a,
                )
            )
        if end_coordinate > split_coordinate:
            piece_start = (
                span_start if start_coordinate >= split_coordinate else split_point
            )
            primitives.append(
                CylinderPrimitive(
                    tuple(float(value) for value in piece_start),
                    tuple(float(value) for value in span_end),
                    bond_style.radius,
                    material_b,
                )
            )
    return tuple(primitives)


def apply_styles(geometry: GeometryModel, styles: StyleConfig) -> StyledGeometry:
    """Resolve atom rules, then create bond, polyhedron, and atom primitives.

    Atom styles are resolved with :func:`resolve_atom_styles`. Bonds are
    created if :attr:`StyleConfig.draw_bonds` is true and both end atoms are
    visible, with radii scaled by :attr:`StyleConfig.bond_size_scale`.
    Polyhedron meshes (and visible edges) are created if
    :attr:`StyleConfig.draw_polyhedra` is true and the resolved
    :class:`PolyhedronStyle` is visible; flat (two-dimensional) polyhedra
    get two-sided lighting. Visible atom spheres are created if
    :attr:`StyleConfig.draw_atoms` is true. Depth shading, if configured,
    is applied to all primitives last.

    Parameters
    ----------
    geometry
        Geometry to style. It is not modified.
    styles
        Style configuration.

    Returns
    -------
    StyledGeometry
        The geometry, generated primitives, and resolved atom styles.

    Raises
    ------
    ValueError, TypeError, IndexError
        If a selection rule returns an invalid selection; see
        :func:`resolve_atom_styles`.
    """

    primitives: list[Primitive] = []
    atom_by_key = {atom.key: atom for atom in geometry.atoms}
    atom_styles = resolve_atom_styles(geometry, styles)

    # Bonds first so atom spheres naturally hide solid-cylinder ends.
    for bond in (geometry.bonds if styles.draw_bonds else ()):
        atom_a = atom_by_key[bond.atom_a]
        atom_b = atom_by_key[bond.atom_b]
        style_a = atom_styles[bond.atom_a]
        style_b = atom_styles[bond.atom_b]
        if not style_a.visible or not style_b.visible:
            continue
        bond_style = styles.bond_style(bond.rule_id)
        bond_style = replace(
            bond_style,
            radius=bond_style.radius * styles.bond_size_scale,
        )

        primitives.extend(
            _bond_primitives(
                atom_a.position,
                atom_b.position,
                style_a,
                style_b,
                bond_style,
                styles.bond_finish,
            )
        )

    if styles.draw_polyhedra:
        for polyhedron in geometry.polyhedra:
            center = atom_by_key[polyhedron.center]
            center_style = atom_styles[polyhedron.center]
            polyhedron_style = styles.polyhedron_style(
                polyhedron.rule_id, polyhedron.center
            )
            if not polyhedron_style.visible:
                continue
            material = polyhedron_style.material_for(
                center_style.color, styles.polyhedron_finish
            )
            primitives.append(
                TriangleMeshPrimitive(
                    vertices=polyhedron.vertices,
                    faces=polyhedron.faces,
                    material=material,
                    reference_position=center.position,
                    two_sided_lighting=polyhedron.dimension == 2,
                )
            )
            edge_style = polyhedron_style.edges
            if edge_style.visible:
                edge_material = edge_style.material_for(
                    material.color, styles.polyhedron_finish
                )
                primitives.extend(
                    CylinderPrimitive(
                        start=polyhedron.vertices[start],
                        end=polyhedron.vertices[end],
                        radius=edge_style.radius,
                        material=edge_material,
                    )
                    for start, end in polyhedron.edges
                )

    if styles.draw_atoms:
        primitives.extend(
            SpherePrimitive(
                atom.position,
                atom_styles[atom.key].radius,
                atom_styles[atom.key].resolved_material(styles.atom_finish),
            )
            for atom in geometry.atoms
            if atom_styles[atom.key].visible
        )
    _apply_depth_shading(primitives, styles.depth_shading)
    return StyledGeometry(geometry, tuple(primitives), atom_styles)
