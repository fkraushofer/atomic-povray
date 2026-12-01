"""Camera, light, background, and complete scene configuration."""

from __future__ import annotations

import numpy as np

from dataclasses import dataclass
from math import isfinite
from numbers import Real
from typing import Literal

from ._defaults import (
    DEFAULT_AMBIENT_LIGHT,
    DEFAULT_BACKGROUND_COLOR,
    DEFAULT_CAMERA_UP,
    DEFAULT_CAMERA_WIDTH,
    DEFAULT_LIGHT_INTENSITY,
    DEFAULT_LIGHT_ANGULAR_DIAMETER,
    DEFAULT_LIGHT_SAMPLES,
    DEFAULT_LIGHT_ADAPTIVE,
)
from .model import Vec3
from .primitives import Color, Primitive
from .profile import DEFAULT_PROFILE, AtomicPovrayProfile


@dataclass(frozen=True)
class Camera:
    """Orthographic or perspective camera aimed at a Cartesian target.

    Prefer the :meth:`orthographic` and :meth:`perspective` constructors,
    which fill unspecified values from a profile. The camera sits at
    :attr:`location`, ``target - direction``.

    Parameters
    ----------
    direction
        Vector from the camera to ``target`` in Å; its length is the camera
        distance.
    target
        Cartesian point the camera looks at, in Å.
    up
        World-space hint for the top of the image. Only its component
        perpendicular to ``direction`` is used; it must not be parallel to
        ``direction``.
    projection
        ``"perspective"`` or ``"orthographic"``.
    angle
        Explicit horizontal field of view in degrees for perspective
        cameras. When ``None``, it is derived from ``width`` and the camera
        distance; see :attr:`effective_angle`. Ignored for orthographic
        cameras.
    width
        Horizontal framing width in Å in the plane through ``target``. The
        image height follows from the render aspect ratio.
    """

    direction: Vec3
    target: Vec3
    up: Vec3 = DEFAULT_CAMERA_UP
    projection: Literal["perspective", "orthographic"] = "perspective"
    angle: float | None = None
    width: float = DEFAULT_CAMERA_WIDTH

    @property
    def location(self) -> Vec3:
        """Return the camera position derived from its target and direction.

        The position is ``target - direction`` in Å.
        """

        return tuple(
            float(target - direction)
            for target, direction in zip(self.target, self.direction)
        )

    @property
    def effective_angle(self) -> float:
        """Return the explicit or width-derived horizontal field of view.

        Without an explicit ``angle``, the angle in degrees is
        ``2 * atan(width / (2 * distance))``, where ``distance`` is the
        length of ``direction``. This keeps the framing at the target equal
        to that of an orthographic camera with the same ``width``.
        """

        if self.angle is not None:
            return self.angle
        distance = float(np.linalg.norm(self.direction))
        return float(np.degrees(2.0 * np.arctan(self.width / (2.0 * distance))))

    @classmethod
    def perspective(
        cls,
        *,
        direction: Vec3 | None = None,
        target: Vec3,
        up: Vec3 | None = None,
        width: float | None = None,
        angle: float | None = None,
        profile: AtomicPovrayProfile = DEFAULT_PROFILE,
    ) -> "Camera":
        """Create a perspective camera with profile defaults.

        Every ``None`` argument falls back to the corresponding
        ``profile.scene`` field.

        Parameters
        ----------
        direction
            Vector from the camera to ``target`` in Å. Defaults to
            ``camera_direction``.
        target
            Cartesian point the camera looks at, in Å.
        up
            World-space up hint. Defaults to ``camera_up``.
        width
            Horizontal framing width in Å at the target. Defaults to
            ``camera_width``.
        angle
            Explicit horizontal field of view in degrees, overriding the
            width-derived angle. Defaults to ``camera_angle``.
        profile
            Profile supplying the scene defaults.

        Returns
        -------
        Camera
            Perspective camera.

        Raises
        ------
        ValueError
            If neither ``direction`` nor the profile defines a direction.
        """

        defaults = profile.scene
        if direction is None:
            direction = defaults.camera_direction
        if direction is None:
            raise ValueError("direction must be passed or defined by the profile")
        return cls(
            direction,
            target,
            defaults.camera_up if up is None else up,
            "perspective",
            angle=defaults.camera_angle if angle is None else angle,
            width=defaults.camera_width if width is None else width,
        )

    @classmethod
    def orthographic(
        cls,
        *,
        direction: Vec3 | None = None,
        target: Vec3,
        up: Vec3 | None = None,
        width: float | None = None,
        profile: AtomicPovrayProfile = DEFAULT_PROFILE,
    ) -> "Camera":
        """Create an orthographic camera with profile defaults.

        Every ``None`` argument falls back to the corresponding
        ``profile.scene`` field. The profile's ``camera_angle`` is not used.

        Parameters
        ----------
        direction
            Vector from the camera to ``target`` in Å. Defaults to
            ``camera_direction``.
        target
            Cartesian point the camera looks at, in Å.
        up
            World-space up hint. Defaults to ``camera_up``.
        width
            Horizontal width of the view in Å. Defaults to
            ``camera_width``.
        profile
            Profile supplying the scene defaults.

        Returns
        -------
        Camera
            Orthographic camera.

        Raises
        ------
        ValueError
            If neither ``direction`` nor the profile defines a direction.
        """

        defaults = profile.scene
        if direction is None:
            direction = defaults.camera_direction
        if direction is None:
            raise ValueError("direction must be passed or defined by the profile")
        return cls(
            direction,
            target,
            defaults.camera_up if up is None else up,
            "orthographic",
            width=defaults.camera_width if width is None else width,
        )


@dataclass(frozen=True)
class PointLight:
    """Point light source.

    Parameters
    ----------
    location
        Cartesian light position in Å.
    color
        Light color; its RGB channels are multiplied by ``intensity``.
    intensity
        Brightness multiplier.
    shadowless
        Illuminate objects without casting shadows.
    """

    location: Vec3
    color: Color = Color(1.0, 1.0, 1.0)
    intensity: float = DEFAULT_LIGHT_INTENSITY
    shadowless: bool = False


@dataclass(frozen=True)
class AreaLight:
    """A square soft light specified by its angular diameter at a target.

    The emitting area is perpendicular to the line from ``location`` to
    ``target``. Its side length is chosen so that it subtends
    ``angular_diameter`` as seen from ``target``. Colocated lights with
    different angular diameters therefore cast shadows of different
    softness. :func:`get_default_light` creates a camera-tracking
    instance.

    Parameters
    ----------
    location
        Cartesian center of the light in Å.
    target
        Cartesian point the light faces, in Å; must differ from
        ``location``.
    color
        Light color; its RGB channels are multiplied by ``intensity``.
    intensity
        Brightness multiplier.
    angular_diameter
        Apparent source size seen from ``target``, in degrees; strictly
        between 0 and 180.
    samples
        Number of POV-Ray area-light samples along the two area axes; both
        must be at least 1.
    adaptive
        Non-negative POV-Ray ``adaptive`` sampling level.
    circular
        Emit POV-Ray ``circular`` to make the square area round.
    orient
        Emit POV-Ray ``orient`` so the area faces each illuminated point.
    jitter
        Emit POV-Ray ``jitter`` to randomize sample positions.

    Raises
    ------
    ValueError
        If ``angular_diameter``, ``samples``, or ``adaptive`` is out of
        range.
    """

    location: Vec3
    target: Vec3 = (0.0, 0.0, 0.0)
    color: Color = Color(1.0, 1.0, 1.0)
    intensity: float = DEFAULT_LIGHT_INTENSITY
    angular_diameter: float = DEFAULT_LIGHT_ANGULAR_DIAMETER
    samples: tuple[int, int] = DEFAULT_LIGHT_SAMPLES
    adaptive: int = DEFAULT_LIGHT_ADAPTIVE
    circular: bool = True
    orient: bool = True
    jitter: bool = False

    def __post_init__(self) -> None:
        if not 0 < self.angular_diameter < 180:
            raise ValueError("angular_diameter must lie between 0 and 180 degrees")
        if len(self.samples) != 2 or any(sample < 1 for sample in self.samples):
            raise ValueError("samples must contain two positive integers")
        if self.adaptive < 0:
            raise ValueError("adaptive must be non-negative")


def get_default_light(
    camera: Camera,
    *,
    intensity: float | None = None,
    angular_diameter: float | None = None,
    samples: tuple[int, int] | None = None,
    adaptive: int | None = None,
    profile: AtomicPovrayProfile = DEFAULT_PROFILE,
) -> AreaLight:
    """Return a soft key light positioned above and right of the camera.

    The light starts at the camera location and is offset by half the camera
    distance along both the camera's corrected up direction and screen-right
    direction. This keeps the illumination consistent as the camera moves or
    rotates. The light faces the camera target. Every ``None`` argument
    falls back to the corresponding ``light_*`` field of
    ``profile.scene``.

    Parameters
    ----------
    camera
        Camera whose location, orientation, and target position the light.
    intensity
        Brightness multiplier.
    angular_diameter
        Apparent source size seen from the target, in degrees.
    samples
        Area-light sample counts along the two area axes.
    adaptive
        POV-Ray adaptive sampling level.
    profile
        Profile supplying the scene defaults.

    Returns
    -------
    AreaLight
        White soft light offset above and to the right of the camera.

    Raises
    ------
    ValueError
        If the camera direction is zero or non-finite, or its up hint is
        parallel to its direction.
    """

    defaults = profile.scene
    distance = float(np.linalg.norm(camera.direction))
    if not isfinite(distance) or distance <= 0:
        raise ValueError("camera direction must be non-zero and finite")

    view = tuple(component / distance for component in camera.direction)
    right_raw = (
        view[1] * camera.up[2] - view[2] * camera.up[1],
        view[2] * camera.up[0] - view[0] * camera.up[2],
        view[0] * camera.up[1] - view[1] * camera.up[0],
    )
    right_length = float(np.linalg.norm(right_raw))
    if not isfinite(right_length) or right_length <= 0:
        raise ValueError("camera up must be finite and not parallel to direction")
    right = tuple(component / right_length for component in right_raw)
    corrected_up = (
        right[1] * view[2] - right[2] * view[1],
        right[2] * view[0] - right[0] * view[2],
        right[0] * view[1] - right[1] * view[0],
    )

    offset = 0.5 * distance
    location = tuple(
        camera_component + offset * (right_component + up_component)
        for camera_component, right_component, up_component in zip(
            camera.location, right, corrected_up
        )
    )
    return AreaLight(
        location=location,
        target=camera.target,
        intensity=defaults.light_intensity if intensity is None else intensity,
        angular_diameter=(
            defaults.light_angular_diameter
            if angular_diameter is None
            else angular_diameter
        ),
        samples=defaults.light_samples if samples is None else samples,
        adaptive=defaults.light_adaptive if adaptive is None else adaptive,
    )


Light = PointLight | AreaLight


@dataclass(frozen=True)
class Background:
    """Uniform scene background.

    Parameters
    ----------
    color
        Background color. Its ``filter`` and ``transmit`` (``1 - alpha``)
        components are written as POV-Ray's filter and transmit channels,
        so ``Color(..., alpha=0.0)`` gives a fully transparent background
        in renders with ``RenderConfig(transparent=True)``.
    """

    color: Color = DEFAULT_BACKGROUND_COLOR


@dataclass(frozen=True)
class Fog:
    """POV-Ray's constant, camera-distance-based atmospheric fog.

    Each pixel is blended toward ``color`` according to the distance
    travelled from the camera. POV-Ray evaluates fog only at render
    quality 9 or higher; lower-quality renders omit it.

    Parameters
    ----------
    distance
        Positive, finite fog distance in Å (POV-Ray ``distance``).
    color
        Fog color; matching the background color gives an atmospheric
        fade. Its ``transmit`` (``1 - alpha``) becomes POV-Ray's fog
        transmit, the minimum translucency of the fog, and its ``filter``
        becomes the fog's filter channel, which tints light passing
        through it.

    Raises
    ------
    ValueError
        If ``distance`` is not positive and finite.
    """

    distance: float
    color: Color = Color(1.0, 1.0, 1.0)

    def __post_init__(self) -> None:
        if not isfinite(self.distance) or self.distance <= 0:
            raise ValueError("fog distance must be positive and finite")


@dataclass(frozen=True)
class Scene:
    """Complete renderer-independent scene ready for SDL serialization.

    Usually created with :func:`make_scene`.

    Parameters
    ----------
    primitives
        All primitives to draw, including any extra primitives.
    camera
        Scene camera.
    lights
        Point and area lights.
    background
        Scene background.
    ambient_light
        Global ambient light color, multiplied by each material's
        ``ambient`` coefficient.
    fog
        Optional atmospheric fog.
    """

    primitives: tuple[Primitive, ...]
    camera: Camera
    lights: tuple[Light, ...]
    background: Background
    ambient_light: Color = DEFAULT_AMBIENT_LIGHT
    fog: Fog | None = None


def make_scene(
    primitives: tuple[Primitive, ...],
    *,
    camera: Camera,
    lights: tuple[Light, ...] = (),
    background: Background | None = None,
    ambient_light: Color | float | None = None,
    fog: Fog | None = None,
    extra_primitives: tuple[Primitive, ...] = (),
    profile: AtomicPovrayProfile = DEFAULT_PROFILE,
) -> Scene:
    """Assemble a scene; extras are a public extension point.

    A scalar ``ambient_light`` is shorthand for a neutral grey color.
    Changing only the camera, lights, background, or fog requires calling
    this function again, but not restyling or rebuilding geometry.

    Parameters
    ----------
    primitives
        Styled primitives, normally ``StyledGeometry.primitives``.
    camera
        Scene camera.
    lights
        Point and area lights. The default is no lights.
    background
        Scene background. Defaults to the profile's ``background_color``.
    ambient_light
        Global ambient light as a :class:`Color` or a non-negative scalar
        ``x`` meaning ``Color(x, x, x)``. Defaults to the profile's
        ``ambient_light``.
    fog
        Optional atmospheric fog.
    extra_primitives
        Externally generated primitives, such as labels or unit-cell
        edges, appended after ``primitives``.
    profile
        Profile supplying the scene defaults.

    Returns
    -------
    Scene
        The assembled scene.

    Raises
    ------
    TypeError
        If ``ambient_light`` is neither a :class:`Color` nor a real number.
    ValueError
        If a scalar ``ambient_light`` is negative or non-finite.
    """

    if ambient_light is None:
        ambient_light = profile.scene.ambient_light
    if isinstance(ambient_light, bool) or not isinstance(
        ambient_light, (Color, Real)
    ):
        raise TypeError("ambient_light must be a Color or a real number")
    if isinstance(ambient_light, Real):
        if not isfinite(ambient_light) or ambient_light < 0:
            raise ValueError("scalar ambient_light must be non-negative and finite")
        ambient_light = Color(*(float(ambient_light),) * 3)

    return Scene(
        primitives=(*primitives, *extra_primitives),
        camera=camera,
        lights=lights,
        background=background or Background(profile.scene.background_color),
        ambient_light=ambient_light,
        fog=fog,
    )
