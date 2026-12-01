"""Generic, renderer-independent scene primitives."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from .model import Vec3


@dataclass(frozen=True, init=False)
class Color:
    """RGB color with POV-Ray filter and transmit channels.

    Channels are linear POV-Ray values. ``alpha`` is accepted as a
    conventional opacity alias and is stored as ``transmit = 1 - alpha``.
    Without ``alpha`` or ``transmit`` the color is fully opaque.

    Parameters
    ----------
    red, green, blue
        Non-negative color channels, normally between 0 and 1. Values above
        1 are allowed.
    alpha
        Optional opacity between 0 and 1, an alias for ``1 - transmit``.
    filter
        POV-Ray filter fraction between 0 and 1: light passing through is
        tinted by the color.
    transmit
        POV-Ray transmit fraction between 0 and 1: light passes through
        untinted.

    Raises
    ------
    ValueError
        If both ``alpha`` and ``transmit`` are given, if an RGB channel is
        negative, or if ``alpha``, ``filter``, or ``transmit`` lies outside
        0 to 1.
    """

    red: float
    green: float
    blue: float
    filter: float
    transmit: float

    def __init__(
        self,
        red: float,
        green: float,
        blue: float,
        alpha: float | None = None,
        *,
        filter: float = 0.0,
        transmit: float | None = None,
    ) -> None:
        if alpha is not None and transmit is not None:
            raise ValueError("alpha and transmit are aliases; pass only one")
        if alpha is not None and not 0 <= alpha <= 1:
            raise ValueError("Alpha must lie between 0 and 1")
        resolved_transmit = (
            0.0 if alpha is None and transmit is None
            else 1.0 - alpha if alpha is not None
            else transmit
        )
        object.__setattr__(self, "red", red)
        object.__setattr__(self, "green", green)
        object.__setattr__(self, "blue", blue)
        object.__setattr__(self, "filter", filter)
        object.__setattr__(self, "transmit", resolved_transmit)
        self._validate()

    def _validate(self) -> None:
        if any(value < 0 for value in (self.red, self.green, self.blue)):
            raise ValueError("RGB color channels must be non-negative")
        if not 0 <= self.filter <= 1:
            raise ValueError("filter must lie between 0 and 1")
        if not 0 <= self.transmit <= 1:
            raise ValueError("transmit must lie between 0 and 1")

    @property
    def alpha(self) -> float:
        """Conventional opacity, retained as an alias of ``1 - transmit``."""

        return 1.0 - self.transmit

    def as_tuple(self) -> tuple[float, float, float, float]:
        """Return the color as an RGBA tuple.

        Returns
        -------
        tuple
            ``(red, green, blue, alpha)``. The filter channel is omitted.
        """

        return self.red, self.green, self.blue, self.alpha

    @classmethod
    def from_hex(cls, value: str, *, alpha: float = 1.0) -> "Color":
        """Create a color from a six-digit hexadecimal string.

        Parameters
        ----------
        value
            Hex color such as ``"#A63B32"`` or ``"A63B32"``. Each channel is
            divided by 255.
        alpha
            Opacity between 0 and 1.

        Returns
        -------
        Color
            The parsed color.

        Raises
        ------
        ValueError
            If ``value`` does not contain exactly six digits after an
            optional leading ``#``, or if ``alpha`` lies outside 0 to 1.
        """

        text = value.removeprefix("#")
        if len(text) != 6:
            raise ValueError("Hex colors must have exactly six digits")
        return cls(
            *(int(text[index : index + 2], 16) / 255 for index in (0, 2, 4)),
            alpha,
        )


@dataclass(frozen=True)
class Material:
    """Complete appearance of a primitive: pigment color plus finish.

    The coefficients are written to a POV-Ray ``finish`` block.

    Parameters
    ----------
    color
        Pigment color, including filter and transmit channels.
    ambient
        Ambient coefficient; POV-Ray multiplies it by the scene's
        ``ambient_light``.
    diffuse
        Diffuse reflection coefficient.
    phong
        Phong highlight strength.
    phong_size
        Phong highlight size; larger values give smaller highlights.
    specular
        Specular highlight strength.
    emission
        Emission coefficient (self-illumination independent of the scene's
        ``ambient_light``).
    """

    color: Color
    ambient: float = 0.10
    diffuse: float = 0.60
    phong: float = 0.0
    phong_size: float = 10.0
    specular: float = 0.0
    emission: float = 0.0


@dataclass(frozen=True)
class Finish:
    """Color-independent POV-Ray finish shared by styled primitives.

    Combine it with a color through :meth:`material`. The fields have the
    same meaning as the corresponding :class:`Material` fields.

    Parameters
    ----------
    ambient
        Ambient coefficient; multiplied by the scene's ``ambient_light``.
    diffuse
        Diffuse reflection coefficient.
    phong
        Phong highlight strength.
    phong_size
        Phong highlight size; larger values give smaller highlights.
    specular
        Specular highlight strength.
    emission
        Emission coefficient.
    """

    ambient: float = 0.10
    diffuse: float = 0.60
    phong: float = 0.0
    phong_size: float = 10.0
    specular: float = 0.0
    emission: float = 0.0

    def material(self, color: Color) -> Material:
        """Combine this finish with a pigment color.

        Parameters
        ----------
        color
            Pigment color of the resulting material.

        Returns
        -------
        Material
            Material with ``color`` and this finish's coefficients.
        """

        return Material(
            color=color,
            ambient=self.ambient,
            emission=self.emission,
            diffuse=self.diffuse,
            phong=self.phong,
            phong_size=self.phong_size,
            specular=self.specular,
        )


@dataclass(frozen=True)
class SpherePrimitive:
    """Sphere in Cartesian world coordinates.

    Parameters
    ----------
    center
        Cartesian center in Å.
    radius
        Radius in Å.
    material
        Appearance of the sphere.
    """

    center: Vec3
    radius: float
    material: Material


@dataclass(frozen=True)
class CylinderPrimitive:
    """Cylinder between two Cartesian end points.

    Parameters
    ----------
    start, end
        Cartesian centers of the two end faces in Å.
    radius
        Radius in Å.
    material
        Appearance of the cylinder.
    """

    start: Vec3
    end: Vec3
    radius: float
    material: Material


@dataclass(frozen=True)
class TextPrimitive:
    """Camera-oriented TrueType text in world coordinates.

    The text is placed with an explicit basis, so it can face the camera in
    any view. :func:`label_atoms` creates these primitives for atom labels.
    POV-Ray renders the string left-aligned from ``position``.

    Parameters
    ----------
    text
        String to render.
    position
        Cartesian anchor of the text origin in Å.
    right
        World direction of the text's horizontal axis.
    up
        World direction of the text's vertical axis.
    normal
        World direction along which the glyphs are extruded, normally
        toward the camera.
    material
        Appearance of the text.
    font
        TrueType font file name or path passed to POV-Ray.
    size
        Scale factor applied to the font glyphs, in Å.
    thickness
        Extrusion depth in unscaled font units; it is multiplied by
        ``size`` together with the glyphs.
    """

    text: str
    position: Vec3
    right: Vec3
    up: Vec3
    normal: Vec3
    material: Material
    font: str = "timrom.ttf"
    size: float = 0.4
    thickness: float = 0.02


@dataclass(frozen=True)
class TriangleMeshPrimitive:
    """Generic triangle mesh hook for external hull/isosurface modules.

    Serialized as a POV-Ray ``mesh2``. Styled polyhedra and external
    modules such as isosurface plugins both use this primitive.

    Parameters
    ----------
    vertices
        Cartesian vertex positions in Å.
    faces
        Triangles as zero-based index triples into ``vertices``.
    material
        Appearance of the mesh.
    normals
        Optional per-vertex normals for smooth shading. When omitted, the
        mesh is rendered faceted.
    reference_position
        Optional Cartesian point representing the mesh for depth shading,
        such as a polyhedron's central atom. When omitted, the vertex
        centroid is used.
    two_sided_lighting
        Illuminate both sides of each triangle, serialized as POV-Ray
        ``double_illuminate``. Needed for planar meshes.

    Raises
    ------
    ValueError
        If ``normals`` is given and its length differs from ``vertices``.
    """

    vertices: tuple[Vec3, ...]
    faces: tuple[tuple[int, int, int], ...]
    material: Material
    normals: tuple[Vec3, ...] | None = None
    reference_position: Vec3 | None = None
    two_sided_lighting: bool = False

    def __post_init__(self) -> None:
        if self.normals is not None and len(self.normals) != len(self.vertices):
            raise ValueError("Triangle mesh normals must match the vertex count")


Primitive: TypeAlias = (
    SpherePrimitive | CylinderPrimitive | TextPrimitive | TriangleMeshPrimitive
)
