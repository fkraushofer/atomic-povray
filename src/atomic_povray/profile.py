"""Immutable, reusable defaults profiles for atomic-povray projects."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import isfinite
from numbers import Real
from types import MappingProxyType

from . import _defaults
from ._atom_styles import CoordinationStyleRule
from .model import Vec3
from .primitives import Color, Finish
from .radiosity import Radiosity


@dataclass(frozen=True)
class ElementOverride:
    """Optional profile-level radius and color for one chemical element.

    Element overrides are partial and sit above the ASE defaults but below
    per-scene :class:`StyleConfig` element styles.

    Parameters
    ----------
    radius
        Atom radius in Å before the atom size scale is applied, or ``None``
        to keep the ASE covalent radius.
    color
        Atom color, or ``None`` to keep the ASE color.

    Raises
    ------
    ValueError
        If ``radius`` is given and is not positive and finite.
    """

    radius: float | None = None
    color: Color | None = None

    def __post_init__(self) -> None:
        if self.radius is not None and (
            not isfinite(self.radius) or self.radius <= 0
        ):
            raise ValueError("element radius must be positive and finite")


@dataclass(frozen=True)
class GeometryDefaults:
    """Profile defaults for bond-rule generation.

    Used by :func:`get_default_bonds`.

    Parameters
    ----------
    bond_scale
        Factor applied to the summed ASE covalent radii to obtain default
        maximum bond lengths.
    hydrogen_bond_max
        Maximum O-H hydrogen-bond distance in Å.
    """

    bond_scale: float = _defaults.DEFAULT_BOND_SCALE
    hydrogen_bond_max: float = _defaults.DEFAULT_HYDROGEN_BOND_MAX


@dataclass(frozen=True)
class StyleDefaults:
    """Profile defaults for :class:`StyleConfig` and style resolution.

    Mappings are stored as read-only views.

    Parameters
    ----------
    preset_style
        Default representation: ``"ball_and_stick"``, ``"space_filling"``,
        or ``"polyhedral"``.
    preset_atom_size_scales
        Atom size scale for each preset, used when :class:`StyleConfig`
        receives neither a profile nor an explicit ``atom_size_scale``.
    atom_size_scale
        Atom size scale used when this profile is passed explicitly to
        :class:`StyleConfig`; it survives preset selection.
    bond_size_scale
        Default scale applied to bond radii.
    bond_radius
        Radius in Å of the default bond style.
    hydrogen_bond_radius
        Radius in Å of the default hydrogen-bond style.
    hydrogen_bond_color
        Hydrogen-bond color, used when the default bond style has no
        color.
    hydrogen_bond_line_style
        Hydrogen-bond line style: ``"solid"``, ``"dashed"``, or
        ``"dotted"``.
    hydrogen_bond_segments
        Number of segments of a dashed or dotted hydrogen bond.
    polyhedron_filter
        Default POV-Ray filter fraction of polyhedron faces.
    polyhedron_transmit
        Default POV-Ray transmit fraction of polyhedron faces.
    atom_finish
        Default :class:`Finish` for atoms.
    bond_finish
        Default :class:`Finish` for bonds.
    polyhedron_finish
        Default :class:`Finish` for polyhedra.
    element_overrides
        Mapping from element symbol to :class:`ElementOverride`.
    coordination_rules
        :class:`CoordinationStyleRule` overrides applied before the
        ``coordination_rules`` of a :class:`StyleConfig` using this profile.
        Any iterable is converted to a tuple. Prefer ``neighbor_elements``
        over ``bond_rules`` filters, because bond-rule identifiers may differ
        between structures.

    Raises
    ------
    TypeError
        If ``element_overrides`` does not map strings to
        :class:`ElementOverride` values, or ``coordination_rules`` contains
        anything other than :class:`CoordinationStyleRule` instances.
    """

    preset_style: str = _defaults.DEFAULT_PRESET_STYLE
    preset_atom_size_scales: Mapping[str, float] = field(
        default_factory=lambda: _defaults.DEFAULT_PRESET_ATOM_SIZE_SCALES
    )
    atom_size_scale: float = _defaults.DEFAULT_ATOM_SIZE_SCALE
    bond_size_scale: float = _defaults.DEFAULT_BOND_SIZE_SCALE
    bond_radius: float = _defaults.DEFAULT_BOND_RADIUS
    hydrogen_bond_radius: float = _defaults.DEFAULT_HYDROGEN_BOND_RADIUS
    hydrogen_bond_color: Color = _defaults.DEFAULT_HYDROGEN_BOND_COLOR
    hydrogen_bond_line_style: str = _defaults.DEFAULT_HYDROGEN_BOND_LINE_STYLE
    hydrogen_bond_segments: int = _defaults.DEFAULT_HYDROGEN_BOND_SEGMENTS
    polyhedron_filter: float = _defaults.DEFAULT_POLYHEDRON_FILTER
    polyhedron_transmit: float = _defaults.DEFAULT_POLYHEDRON_TRANSMIT
    atom_finish: Finish = _defaults.DEFAULT_ATOM_FINISH
    bond_finish: Finish = _defaults.DEFAULT_BOND_FINISH
    polyhedron_finish: Finish = _defaults.DEFAULT_POLYHEDRON_FINISH
    element_overrides: Mapping[str, ElementOverride] = field(default_factory=dict)
    coordination_rules: tuple[CoordinationStyleRule, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "preset_atom_size_scales",
            MappingProxyType(dict(self.preset_atom_size_scales)),
        )
        overrides = dict(self.element_overrides)
        if not all(
            isinstance(symbol, str) and isinstance(value, ElementOverride)
            for symbol, value in overrides.items()
        ):
            raise TypeError(
                "element_overrides must map symbols to ElementOverride values"
            )
        object.__setattr__(self, "element_overrides", MappingProxyType(overrides))
        rules = tuple(self.coordination_rules)
        if not all(isinstance(rule, CoordinationStyleRule) for rule in rules):
            raise TypeError(
                "coordination_rules must contain CoordinationStyleRule values"
            )
        object.__setattr__(self, "coordination_rules", rules)


@dataclass(frozen=True)
class SceneDefaults:
    """Profile defaults for cameras, the default light, and scenes.

    Used by :meth:`Camera.orthographic`, :meth:`Camera.perspective`,
    :func:`get_default_light`, and :func:`make_scene`.

    Parameters
    ----------
    camera_direction
        Default vector from camera to target in Å, or ``None`` to require
        an explicit direction.
    camera_up
        Default world-space up hint.
    camera_angle
        Explicit perspective field of view in degrees, or ``None`` to
        derive it from the width and camera distance.
    camera_width
        Default horizontal framing width in Å.
    light_intensity
        Intensity of the default light.
    light_angular_diameter
        Angular diameter in degrees of the default area light.
    light_samples
        Area-light sample counts of the default light.
    light_adaptive
        POV-Ray adaptive sampling level of the default light.
    background_color
        Default background color.
    ambient_light
        Default global ambient light. A non-negative scalar ``x`` is
        converted to ``Color(x, x, x)``.

    Raises
    ------
    TypeError
        If ``ambient_light`` is neither a :class:`Color` nor a real number.
    ValueError
        If a scalar ``ambient_light`` is negative or non-finite.
    """

    camera_direction: Vec3 | None = None
    camera_up: Vec3 = _defaults.DEFAULT_CAMERA_UP
    camera_angle: float | None = None
    camera_width: float = _defaults.DEFAULT_CAMERA_WIDTH
    light_intensity: float = _defaults.DEFAULT_LIGHT_INTENSITY
    light_angular_diameter: float = _defaults.DEFAULT_LIGHT_ANGULAR_DIAMETER
    light_samples: tuple[int, int] = _defaults.DEFAULT_LIGHT_SAMPLES
    light_adaptive: int = _defaults.DEFAULT_LIGHT_ADAPTIVE
    background_color: Color = _defaults.DEFAULT_BACKGROUND_COLOR
    ambient_light: Color | float = _defaults.DEFAULT_AMBIENT_LIGHT

    def __post_init__(self) -> None:
        ambient = self.ambient_light
        if isinstance(ambient, bool) or not isinstance(ambient, (Color, Real)):
            raise TypeError("ambient_light must be a Color or a real number")
        if isinstance(ambient, Real):
            if not isfinite(ambient) or ambient < 0:
                raise ValueError("scalar ambient_light must be non-negative and finite")
            object.__setattr__(self, "ambient_light", Color(*(float(ambient),) * 3))


@dataclass(frozen=True)
class LabelDefaults:
    """Profile defaults for :func:`label_atoms`.

    Parameters
    ----------
    offset
        Label offset in Å along image-right, image-up, and toward-camera.
    size
        Text scale in Å.
    thickness
        Text extrusion depth in unscaled font units.
    font
        TrueType font file name or path.
    color
        Text color.
    """

    offset: Vec3 = _defaults.DEFAULT_LABEL_OFFSET
    size: float = _defaults.DEFAULT_LABEL_SIZE
    thickness: float = _defaults.DEFAULT_LABEL_THICKNESS
    font: str = _defaults.DEFAULT_LABEL_FONT
    color: Color = _defaults.DEFAULT_LABEL_COLOR


@dataclass(frozen=True)
class RenderDefaults:
    """Profile defaults for :class:`RenderConfig` and SDL output.

    Values are validated when a :class:`RenderConfig` is created.

    Parameters
    ----------
    width, height
        Image size in pixels; their ratio also sets the camera aspect
        ratio.
    quality
        POV-Ray render quality from 0 to 11. Fog requires at least 9.
    antialias
        Enable antialiasing.
    antialias_threshold
        Optional POV-Ray ``Antialias_Threshold``.
    sampling_method
        Optional POV-Ray ``Sampling_Method`` (1, 2, or 3).
    display_gamma
        Optional POV-Ray ``Display_Gamma``.
    file_gamma
        Optional POV-Ray ``File_Gamma``.
    transparent
        Write an alpha channel (``Output_Alpha``).
    display
        Show the POV-Ray render window.
    executable
        POV-Ray executable name or path.
    povray_version
        SDL ``#version`` as ``"major.minor"``.
    max_trace_level
        Optional positive POV-Ray ``max_trace_level``.
    radiosity
        Optional :class:`Radiosity` settings; ``None`` disables radiosity.
    additional_pov
        Optional raw SDL inserted after ``global_settings``.
    additional_ini
        Optional raw INI lines appended to the render settings.
    """

    width: int = _defaults.DEFAULT_RENDER_WIDTH
    height: int = _defaults.DEFAULT_RENDER_HEIGHT
    quality: int = _defaults.DEFAULT_RENDER_QUALITY
    antialias: bool = _defaults.DEFAULT_RENDER_ANTIALIAS
    antialias_threshold: float | None = _defaults.DEFAULT_RENDER_ANTIALIAS_THRESHOLD
    sampling_method: int | None = _defaults.DEFAULT_RENDER_SAMPLING_METHOD
    display_gamma: float | None = _defaults.DEFAULT_RENDER_DISPLAY_GAMMA
    file_gamma: float | None = _defaults.DEFAULT_RENDER_FILE_GAMMA
    transparent: bool = _defaults.DEFAULT_RENDER_TRANSPARENT
    display: bool = _defaults.DEFAULT_RENDER_DISPLAY
    executable: str = _defaults.DEFAULT_POVRAY_EXECUTABLE
    povray_version: str = _defaults.DEFAULT_POVRAY_VERSION
    max_trace_level: int | None = _defaults.DEFAULT_RENDER_MAX_TRACE_LEVEL
    radiosity: Radiosity | None = _defaults.DEFAULT_RENDER_RADIOSITY
    additional_pov: str | None = _defaults.DEFAULT_RENDER_ADDITIONAL_POV
    additional_ini: str | None = _defaults.DEFAULT_RENDER_ADDITIONAL_INI


@dataclass(frozen=True)
class AtomicPovrayProfile:
    """One portable set of project-wide atomic-povray defaults.

    Build project profiles from ``DEFAULT_PROFILE`` with
    :func:`dataclasses.replace` and pass them to the stages whose defaults
    they should supply. Explicit arguments override profile fields.

    Parameters
    ----------
    geometry
        Bond-rule generation defaults.
    style
        Styling defaults.
    scene
        Camera, light, and scene defaults.
    labels
        Atom-label defaults.
    render
        Render and SDL output defaults.
    """

    geometry: GeometryDefaults = field(default_factory=GeometryDefaults)
    style: StyleDefaults = field(default_factory=StyleDefaults)
    scene: SceneDefaults = field(default_factory=SceneDefaults)
    labels: LabelDefaults = field(default_factory=LabelDefaults)
    render: RenderDefaults = field(default_factory=RenderDefaults)


DEFAULT_PROFILE = AtomicPovrayProfile()
