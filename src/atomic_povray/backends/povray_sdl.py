"""Direct declarative POV-Ray SDL backend."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import radians, tan
from pathlib import Path
import subprocess
import sys
import warnings

import numpy as np

from ..model import Vec3
from ..primitives import (
    Color,
    CylinderPrimitive,
    Material,
    Primitive,
    SpherePrimitive,
    TextPrimitive,
    TriangleMeshPrimitive,
)
from ..profile import DEFAULT_PROFILE, AtomicPovrayProfile
from ..radiosity import Radiosity
from ..scene import AreaLight, Camera, PointLight, Scene


class _Unset(Enum):
    """Marker for render settings that should fall back to the profile."""

    UNSET = "UNSET"

    def __repr__(self) -> str:
        return "UNSET"


UNSET = _Unset.UNSET
"""Default for optional render settings: use the profile's value.

For settings whose value may legitimately be ``None`` (for example
``radiosity`` or ``max_trace_level``), passing ``None`` explicitly disables
the setting even when the profile enables it, while leaving the argument at
``UNSET`` uses the profile default.
"""


def _number(value: float) -> str:
    return f"{float(value):.9g}"


def _vector(vector: Vec3) -> str:
    return "<" + ", ".join(_number(value) for value in vector) + ">"


def _color(color: Color) -> str:
    """Serialize a color, keeping POV-Ray's filter and transmit distinct."""

    channels = (
        f"{_number(color.red)}, {_number(color.green)}, {_number(color.blue)}"
    )
    if color.filter and color.transmit:
        return f"rgbft <{channels}, {_number(color.filter)}, {_number(color.transmit)}>"
    if color.filter:
        return f"rgbf <{channels}, {_number(color.filter)}>"
    if color.transmit:
        return f"rgbt <{channels}, {_number(color.transmit)}>"
    return f"rgb <{channels}>"


def _pigment(color: Color) -> str:
    return f"pigment {{ color {_color(color)} }}"


def _finish(material: Material) -> str:
    return (
        "finish { "
        f"ambient {_number(material.ambient)} "
        f"emission {_number(material.emission)} "
        f"diffuse {_number(material.diffuse)} "
        f"phong {_number(material.phong)} "
        f"phong_size {_number(material.phong_size)} "
        f"specular {_number(material.specular)}"
        " }"
    )


def _material(material: Material) -> str:
    return f"{_pigment(material.color)} {_finish(material)}"


def _quoted(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def _text_matrix(primitive: TextPrimitive) -> str:
    right = primitive.right
    up = primitive.up
    normal = primitive.normal
    position = primitive.position
    values = (*right, *up, *normal, *position)
    return "<" + ", ".join(_number(value) for value in values) + ">"


def _primitive_to_sdl(primitive: Primitive) -> str:
    if isinstance(primitive, SpherePrimitive):
        return (
            f"sphere {{ {_vector(primitive.center)}, {_number(primitive.radius)} "
            f"{_material(primitive.material)} }}"
        )
    if isinstance(primitive, CylinderPrimitive):
        return (
            f"cylinder {{ {_vector(primitive.start)}, {_vector(primitive.end)}, "
            f"{_number(primitive.radius)} {_material(primitive.material)} }}"
        )
    if isinstance(primitive, TextPrimitive):
        return (
            'text { ttf '
            f'"{_quoted(primitive.font)}" "{_quoted(primitive.text)}" '
            f'{_number(primitive.thickness)}, 0 '
            f'{_material(primitive.material)} '
            f'scale {_number(primitive.size)} '
            f'matrix {_text_matrix(primitive)} }}'
        )
    if isinstance(primitive, TriangleMeshPrimitive):
        lines = ["mesh2 {"]
        lines.append(f"  vertex_vectors {{ {len(primitive.vertices)},")
        lines.extend(f"    {_vector(vertex)}," for vertex in primitive.vertices)
        lines.append("  }")
        if primitive.normals is not None:
            lines.append(f"  normal_vectors {{ {len(primitive.normals)},")
            lines.extend(f"    {_vector(normal)}," for normal in primitive.normals)
            lines.append("  }")
        lines.append(f"  face_indices {{ {len(primitive.faces)},")
        lines.extend(
            f"    <{face[0]}, {face[1]}, {face[2]}>,"
            for face in primitive.faces
        )
        lines.append("  }")
        if primitive.normals is not None:
            lines.append(f"  normal_indices {{ {len(primitive.faces)},")
            lines.extend(
                f"    <{face[0]}, {face[1]}, {face[2]}>,"
                for face in primitive.faces
            )
            lines.append("  }")
        lines.append(f"  {_material(primitive.material)}")
        if primitive.two_sided_lighting:
            lines.append("  double_illuminate")
        lines.append("}")
        return "\n".join(lines)
    raise TypeError(f"Unsupported primitive type: {type(primitive).__name__}")


def _camera_to_sdl(camera: Camera, aspect_ratio: float) -> str:
    view = np.asarray(camera.direction, dtype=float)
    up_hint = np.asarray(camera.up, dtype=float)
    view /= np.linalg.norm(view)
    right = np.cross(view, up_hint)
    if np.linalg.norm(right) < 1e-12:
        raise ValueError("Camera up vector must not be parallel to the view direction")
    right /= np.linalg.norm(right)
    true_up = np.cross(right, view)
    true_up /= np.linalg.norm(true_up)

    lines = ["camera {"]
    if camera.projection == "orthographic":
        lines.append("  orthographic")
        right_vector = tuple(float(value) for value in right * camera.width)
        up_vector = tuple(
            float(value) for value in true_up * camera.width / aspect_ratio
        )
    else:
        right_vector = tuple(float(value) for value in right * aspect_ratio)
        up_vector = tuple(float(value) for value in true_up)
    # Emit the completed world-space basis directly. A following look_at would
    # rotate right and up again, making the result depend on POV-Ray's default
    # camera orientation rather than solely on Camera.direction and Camera.up.
    lines.extend(
        (
            f"  location {_vector(camera.location)}",
            f"  direction {_vector(tuple(float(value) for value in view))}",
            f"  right {_vector(right_vector)}",
            f"  up {_vector(up_vector)}",
        )
    )
    if camera.projection == "perspective":
        lines.append(f"  angle {_number(camera.effective_angle)}")
    lines.append("}")
    return "\n".join(lines)


def _light_color(light: PointLight | AreaLight) -> tuple[float, float, float]:
    return tuple(
        channel * light.intensity
        for channel in (light.color.red, light.color.green, light.color.blue)
    )


def _area_light_axes(light: AreaLight) -> tuple[Vec3, Vec3]:
    location = np.asarray(light.location, dtype=float)
    target = np.asarray(light.target, dtype=float)
    direction = target - location
    distance = np.linalg.norm(direction)
    if distance < 1e-12:
        raise ValueError("Area-light target must differ from its location")
    direction /= distance

    reference = np.array((0.0, 0.0, 1.0))
    if abs(float(np.dot(direction, reference))) > 0.99:
        reference = np.array((0.0, 1.0, 0.0))
    axis_a = np.cross(direction, reference)
    axis_a /= np.linalg.norm(axis_a)
    axis_b = np.cross(direction, axis_a)
    side = 2.0 * distance * tan(radians(light.angular_diameter) / 2.0)
    return (
        tuple(float(value) for value in axis_a * side),
        tuple(float(value) for value in axis_b * side),
    )


def _light_to_sdl(light: PointLight | AreaLight) -> str:
    color = _light_color(light)
    if isinstance(light, PointLight):
        shadowless = " shadowless" if light.shadowless else ""
        return (
            f"light_source {{ {_vector(light.location)} color rgb "
            f"{_vector(color)}{shadowless} }}"
        )

    axis_a, axis_b = _area_light_axes(light)
    options = [f"adaptive {light.adaptive}"]
    if light.circular:
        options.append("circular")
    if light.orient:
        options.append("orient")
    if light.jitter:
        options.append("jitter")
    return "\n".join(
        (
            f"light_source {{ {_vector(light.location)} color rgb {_vector(color)}",
            f"  area_light {_vector(axis_a)}, {_vector(axis_b)}, "
            f"{light.samples[0]}, {light.samples[1]}",
            "  " + " ".join(options),
            "}",
        )
    )


def _validate_povray_version(value: str) -> str:
    parts = value.split(".")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise ValueError("povray_version must have the form 'major.minor'")
    return value


def _radiosity_to_sdl(radiosity: Radiosity) -> list[str]:
    return [
        "  radiosity {",
        f"    pretrace_start {_number(radiosity.pretrace_start)}",
        f"    pretrace_end {_number(radiosity.pretrace_end)}",
        f"    count {radiosity.count}",
        f"    error_bound {_number(radiosity.error_bound)}",
        f"    recursion_limit {radiosity.recursion_limit}",
        "  }",
    ]


def _warn_for_radiosity_ambient(scene: Scene, radiosity: Radiosity | None) -> None:
    ambient_light_is_nonzero = any(
        channel != 0
        for channel in (
            scene.ambient_light.red,
            scene.ambient_light.green,
            scene.ambient_light.blue,
        )
    )
    if radiosity is not None and ambient_light_is_nonzero and any(
        primitive.material.ambient != 0 for primitive in scene.primitives
    ):
        warnings.warn(
            "Radiosity is enabled while one or more materials have ambient != 0. "
            "This can make indirect illumination look washed out; ambient=0 is "
            "usually a better starting point. Rendering will continue.",
            UserWarning,
            stacklevel=3,
        )


def scene_to_sdl(
    scene: Scene,
    *,
    aspect_ratio: float | None = None,
    povray_version: str | None = None,
    max_trace_level: int | None | _Unset = UNSET,
    radiosity: Radiosity | None | _Unset = UNSET,
    additional_pov: str | None | _Unset = UNSET,
    profile: AtomicPovrayProfile = DEFAULT_PROFILE,
) -> str:
    """Serialize a scene as POV-Ray SDL text.

    The output starts with a ``#version`` directive and a
    ``global_settings`` block that always contains ``assumed_gamma 1.0``
    and the scene's ambient light, followed by optional raw SDL, the
    camera, background, optional fog, lights, and one statement per
    primitive.

    Parameters
    ----------
    scene
        Assembled scene to serialize.
    aspect_ratio
        Image width divided by height, used to size the camera's ``up``
        and ``right`` vectors. Defaults to the profile's render width
        divided by its height.
    povray_version
        SDL version written to the ``#version`` directive, in the form
        ``"major.minor"``. Defaults to the profile's version (``"3.7"``
        in the default profile).
    max_trace_level
        Optional ``max_trace_level`` written to ``global_settings``.
        Defaults to the profile's value; ``None`` omits it.
    radiosity
        Optional radiosity settings written to ``global_settings``.
        Defaults to the profile's radiosity setting; ``None`` disables
        radiosity even when the profile enables it. A warning is issued
        when radiosity is combined with a nonzero ambient light and
        materials with nonzero ambient.
    additional_pov
        Raw SDL inserted verbatim after ``global_settings`` and before
        the camera. This is an unchecked escape hatch. Defaults to the
        profile's value; ``None`` omits it.
    profile
        Profile supplying defaults for unspecified arguments.

    Returns
    -------
    str
        Complete SDL source for the scene.

    Raises
    ------
    ValueError
        If ``povray_version`` is not of the form ``"major.minor"`` or
        ``max_trace_level`` is not positive.
    TypeError
        If ``max_trace_level`` is not an integer.
    """
    if aspect_ratio is None:
        aspect_ratio = profile.render.width / profile.render.height
    if povray_version is None:
        povray_version = profile.render.povray_version
    ambient = scene.ambient_light
    if max_trace_level is UNSET:
        max_trace_level = profile.render.max_trace_level
    if radiosity is UNSET:
        radiosity = profile.render.radiosity
    if additional_pov is UNSET:
        additional_pov = profile.render.additional_pov
    _warn_for_radiosity_ambient(scene, radiosity)
    povray_version = _validate_povray_version(povray_version)
    lines = [
        f"#version {povray_version};",
        "global_settings {",
        "  assumed_gamma 1.0",
        f"  ambient_light rgb <{_number(ambient.red)}, "
        f"{_number(ambient.green)}, {_number(ambient.blue)}>",
    ]
    if max_trace_level is not None:
        if not isinstance(max_trace_level, int) or isinstance(max_trace_level, bool):
            raise TypeError("max_trace_level must be an integer")
        if max_trace_level < 1:
            raise ValueError("max_trace_level must be positive")
        lines.append(f"  max_trace_level {max_trace_level}")
    if radiosity is not None:
        lines.extend(_radiosity_to_sdl(radiosity))
    lines.extend(("}", ""))
    if additional_pov:
        lines.extend((additional_pov.rstrip("\n"), ""))
    lines.extend(
        (
            _camera_to_sdl(scene.camera, aspect_ratio),
            "",
            f"background {{ color {_color(scene.background.color)} }}",
        )
    )
    if scene.fog is not None:
        fog = scene.fog
        lines.extend(
            (
                "",
                "fog {",
                "  fog_type 1",
                f"  distance {_number(fog.distance)}",
                f"  color {_color(fog.color)}",
                "}",
            )
        )
    lines.extend(_light_to_sdl(light) for light in scene.lights)
    lines.append("")
    lines.extend(_primitive_to_sdl(primitive) for primitive in scene.primitives)
    lines.append("")
    return "\n".join(lines)


def write_scene(
    scene: Scene,
    filename: str | Path,
    *,
    width: int | None = None,
    height: int | None = None,
    povray_version: str | None = None,
    max_trace_level: int | None | _Unset = UNSET,
    radiosity: Radiosity | None | _Unset = UNSET,
    additional_pov: str | None | _Unset = UNSET,
    profile: AtomicPovrayProfile = DEFAULT_PROFILE,
) -> Path:
    """Write a scene as a standalone POV-Ray ``.pov`` file.

    Only the SDL scene description is written. Image size, quality,
    antialiasing, gamma, and alpha output are render settings; use
    :func:`write_ini` to write a matching ``.ini`` file, because opening
    the ``.pov`` file alone does not reproduce those settings.

    Parameters
    ----------
    scene
        Assembled scene to serialize.
    filename
        Destination path. Its parent directory must already exist.
    width, height
        Intended image size in pixels; only their ratio is used, to size
        the camera. Default to the profile's render size.
    povray_version
        SDL version for the ``#version`` directive. Defaults to the
        profile's version.
    max_trace_level
        Optional ``max_trace_level`` for ``global_settings``. Defaults to
        the profile's value; ``None`` omits it.
    radiosity
        Optional radiosity settings. Defaults to the profile's setting;
        ``None`` disables radiosity.
    additional_pov
        Raw SDL inserted verbatim after ``global_settings``. Defaults to
        the profile's value; ``None`` omits it.
    profile
        Profile supplying defaults for unspecified arguments.

    Returns
    -------
    Path
        Path of the written file.

    Raises
    ------
    ValueError
        If ``povray_version`` or ``max_trace_level`` is invalid.
    TypeError
        If ``max_trace_level`` is not an integer.

    See Also
    --------
    scene_to_sdl : Return the SDL text without writing a file.
    """
    width = profile.render.width if width is None else width
    height = profile.render.height if height is None else height
    povray_version = (
        profile.render.povray_version if povray_version is None else povray_version
    )
    path = Path(filename)
    path.write_text(
        scene_to_sdl(
            scene,
            aspect_ratio=width / height,
            povray_version=povray_version,
            max_trace_level=max_trace_level,
            radiosity=radiosity,
            additional_pov=additional_pov,
            profile=profile,
        ),
        encoding="utf-8",
    )
    return path


_REQUIRED_RENDER_FIELDS = (
    "width",
    "height",
    "quality",
    "antialias",
    "transparent",
    "display",
    "executable",
    "povray_version",
)
_OPTIONAL_RENDER_FIELDS = (
    "antialias_threshold",
    "sampling_method",
    "display_gamma",
    "file_gamma",
    "max_trace_level",
    "radiosity",
    "additional_pov",
    "additional_ini",
)


@dataclass(frozen=True)
class RenderConfig:
    """POV-Ray render settings shared by INI export and rendering.

    Every field left unset is filled from ``profile.render`` when the
    configuration is created. For settings that cannot be switched off
    (``width``, ``height``, ``quality``, ``antialias``, ``transparent``,
    ``display``, ``executable``, ``povray_version``), an explicit ``None``
    also means "use the profile". For the optional settings
    (``antialias_threshold``, ``sampling_method``, ``display_gamma``,
    ``file_gamma``, ``max_trace_level``, ``radiosity``, ``additional_pov``,
    ``additional_ini``), an explicit ``None`` disables the setting even
    when the profile enables it, for example
    ``RenderConfig(profile=p, radiosity=None)`` or
    ``dataclasses.replace(config, radiosity=None)``. Disabled optional
    settings are omitted from the generated INI or SDL, so POV-Ray's own
    defaults apply. Changing these settings never rebuilds geometry.

    Parameters
    ----------
    width, height
        Image size in pixels (``800`` x ``600`` by default). The ratio
        also sets the camera aspect ratio.
    quality
        POV-Ray ``Quality`` setting from 0 to 11 (default ``5``).
        Transparency and fog require quality 9 or higher.
    antialias
        Whether to enable antialiasing (default ``True``).
    antialias_threshold
        Optional ``Antialias_Threshold``; must be positive.
    sampling_method
        Optional antialiasing ``Sampling_Method``: 1, 2, or 3.
    display_gamma
        Optional ``Display_Gamma``; must be positive. Independent of the
        ``assumed_gamma 1.0`` written into the scene.
    file_gamma
        Optional ``File_Gamma`` for the output image; must be positive.
    transparent
        Whether to write an alpha channel (``Output_Alpha``, default
        ``False``).
    display
        Whether POV-Ray shows its render preview window (default
        ``True``). When false on Windows, the process window is hidden.
    executable
        POV-Ray executable name or path (default ``"povray"``). Names
        starting with ``pvengine`` or ``povwin`` are called as
        ``exe /NR /RENDER file.ini /EXIT``; ``/NR`` stops POV-Ray for
        Windows from reopening editor files from its previous session.
    povray_version
        SDL ``#version``, in the form ``"major.minor"`` (default
        ``"3.7"``).
    max_trace_level
        Optional positive integer ``max_trace_level`` for the scene.
    radiosity
        Optional :class:`Radiosity` settings for the scene.
    additional_pov
        Raw SDL inserted verbatim after ``global_settings``. Unchecked
        escape hatch.
    additional_ini
        Raw INI lines appended verbatim to the generated INI file.
        Unchecked escape hatch.
    profile
        Profile whose ``render`` defaults fill unset fields.

    Raises
    ------
    ValueError
        If a size, quality, threshold, sampling method, gamma,
        ``max_trace_level``, or ``povray_version`` value is invalid.
    TypeError
        If ``max_trace_level`` is not an integer.
    """

    width: int | None | _Unset = UNSET
    height: int | None | _Unset = UNSET
    quality: int | None | _Unset = UNSET
    antialias: bool | None | _Unset = UNSET
    antialias_threshold: float | None | _Unset = UNSET
    sampling_method: int | None | _Unset = UNSET
    display_gamma: float | None | _Unset = UNSET
    file_gamma: float | None | _Unset = UNSET
    transparent: bool | None | _Unset = UNSET
    display: bool | None | _Unset = UNSET
    executable: str | None | _Unset = UNSET
    povray_version: str | None | _Unset = UNSET
    max_trace_level: int | None | _Unset = UNSET
    radiosity: Radiosity | None | _Unset = UNSET
    additional_pov: str | None | _Unset = UNSET
    additional_ini: str | None | _Unset = UNSET
    profile: AtomicPovrayProfile = DEFAULT_PROFILE

    def __post_init__(self) -> None:
        defaults = self.profile.render
        for name in _REQUIRED_RENDER_FIELDS:
            # ``None`` is kept as a backward-compatible "use the profile"
            # spelling for settings that cannot be switched off.
            value = getattr(self, name)
            if value is None or value is UNSET:
                object.__setattr__(self, name, getattr(defaults, name))
        for name in _OPTIONAL_RENDER_FIELDS:
            # Explicit ``None`` switches the setting off; only UNSET falls
            # back to the profile.
            if getattr(self, name) is UNSET:
                object.__setattr__(self, name, getattr(defaults, name))
        if self.width < 1 or self.height < 1:
            raise ValueError("Render width and height must be positive")
        if not 0 <= self.quality <= 11:
            raise ValueError("POV-Ray quality must lie between 0 and 11")
        if self.antialias_threshold is not None and self.antialias_threshold <= 0:
            raise ValueError("antialias_threshold must be positive")
        if self.sampling_method not in (None, 1, 2, 3):
            raise ValueError("sampling_method must be 1, 2, or 3")
        if self.display_gamma is not None and self.display_gamma <= 0:
            raise ValueError("display_gamma must be positive")
        if self.file_gamma is not None and self.file_gamma <= 0:
            raise ValueError("file_gamma must be positive")
        if self.max_trace_level is not None:
            if not isinstance(self.max_trace_level, int) or isinstance(
                self.max_trace_level, bool
            ):
                raise TypeError("max_trace_level must be an integer")
            if self.max_trace_level < 1:
                raise ValueError("max_trace_level must be positive")
        _validate_povray_version(self.povray_version)


@dataclass(frozen=True)
class RenderResult:
    """Paths and process output of a completed :func:`render_scene` call.

    Parameters
    ----------
    image_path
        Path of the rendered PNG image.
    scene_path
        Path of the generated ``.pov`` file. It no longer exists when
        the render used ``cleanup=True``.
    ini_path
        Path of the generated ``.ini`` file. It no longer exists when
        the render used ``cleanup=True``.
    command
        Command line used to start POV-Ray.
    stdout
        Captured standard output of the POV-Ray process.
    stderr
        Captured standard error of the POV-Ray process.
    """

    image_path: Path
    scene_path: Path
    ini_path: Path
    command: tuple[str, ...]
    stdout: str
    stderr: str


def write_ini(
    scene_path: str | Path,
    image_path: str | Path,
    config: RenderConfig | None = None,
    *,
    filename: str | Path | None = None,
) -> Path:
    """Write POV-Ray render settings without starting the renderer.

    The INI file names the input scene and output image by absolute path
    and records size, quality, display, antialiasing, PNG output type,
    alpha output, and any optional threshold, sampling, and gamma
    settings. ``config.additional_ini`` is appended verbatim. Rendering
    the INI file reproduces these settings; opening only the ``.pov``
    file does not.

    Parameters
    ----------
    scene_path
        Scene file referenced as ``Input_File_Name``.
    image_path
        Image file referenced as ``Output_File_Name``.
    config
        Render settings. Defaults to ``RenderConfig()``.
    filename
        Destination of the INI file. Defaults to ``image_path`` with an
        ``.ini`` suffix. Missing parent directories are created.

    Returns
    -------
    Path
        Path of the written INI file.
    """

    config = config or RenderConfig()
    scene_path = Path(scene_path)
    image_path = Path(image_path)
    ini_path = Path(filename) if filename is not None else image_path.with_suffix(".ini")
    ini_path.parent.mkdir(parents=True, exist_ok=True)
    values: dict[str, object] = {
        "Input_File_Name": str(scene_path.resolve()),
        "Output_File_Name": str(image_path.resolve()),
        "Width": config.width,
        "Height": config.height,
        "Quality": config.quality,
        "Display": "On" if config.display else "Off",
        "Antialias": "On" if config.antialias else "Off",
        "Output_File_Type": "N",
        "Output_Alpha": "On" if config.transparent else "Off",
    }
    optional_values = {
        "Antialias_Threshold": config.antialias_threshold,
        "Sampling_Method": config.sampling_method,
        "Display_Gamma": config.display_gamma,
        "File_Gamma": config.file_gamma,
    }
    values.update(
        (key, value) for key, value in optional_values.items() if value is not None
    )
    lines = [f"{key}={value}" for key, value in values.items()]
    if config.additional_ini:
        lines.append(config.additional_ini.rstrip("\n"))
    ini_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ini_path


def render_scene(
    scene: Scene,
    output: str | Path,
    config: RenderConfig | None = None,
    *,
    cleanup: bool = False,
) -> RenderResult:
    """Write and render a scene with POV-Ray.

    When ``cleanup`` is true, remove the generated scene and INI files after a
    successful render. Failed renders retain both files for inspection.

    The scene and INI files are written beside the output image, using
    the image path with ``.pov`` and ``.ini`` suffixes, and POV-Ray is
    run on the INI file from the image directory. SDL fallbacks come from
    ``config.profile``, as in the interactive renderer, and both use the
    same POV-Ray command line (see :class:`RenderConfig`). A warning is
    issued when the scene contains fog but ``config.quality`` is below 9.

    Parameters
    ----------
    scene
        Assembled scene to render.
    output
        Path of the output PNG image. Missing parent directories are
        created.
    config
        Render settings. Defaults to ``RenderConfig()``.
    cleanup
        Whether to delete the generated ``.pov`` and ``.ini`` files after
        a successful render.

    Returns
    -------
    RenderResult
        Paths, command, and captured output of the render.

    Raises
    ------
    subprocess.CalledProcessError
        If POV-Ray exits with a nonzero status.
    """

    config = config or RenderConfig()
    if scene.fog is not None and config.quality < 9:
        warnings.warn(
            "POV-Ray fog requires quality 9 or higher and will not be rendered "
            f"at quality {config.quality}. Low quality remains useful for "
            "preview renders.",
            UserWarning,
            stacklevel=2,
        )
    image_path = Path(output)
    image_path.parent.mkdir(parents=True, exist_ok=True)
    scene_path = image_path.with_suffix(".pov")
    write_scene(
        scene,
        scene_path,
        width=config.width,
        height=config.height,
        povray_version=config.povray_version,
        max_trace_level=config.max_trace_level,
        radiosity=config.radiosity,
        additional_pov=config.additional_pov,
        profile=config.profile,
    )
    ini_path = write_ini(scene_path, image_path, config)

    command = _povray_command(config.executable, ini_path.name)
    process_kwargs = _hidden_windows_process_kwargs() if not config.display else {}
    completed = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        cwd=image_path.parent.resolve(),
        **process_kwargs,
    )
    result = RenderResult(
        image_path,
        scene_path,
        ini_path,
        command,
        completed.stdout,
        completed.stderr,
    )
    if cleanup:
        scene_path.unlink()
        ini_path.unlink()
    return result


def _povray_command(executable: str, ini_name: str) -> tuple[str, ...]:
    """Return the POV-Ray command line used by every render path.

    The Windows GUI (``pvengine``/``povwin``) gets ``/NR`` so it does not
    reopen editor files from its previous session, ``/RENDER`` to render the
    INI file, and ``/EXIT`` to close once finished. Other executables receive
    the INI file as their only argument.
    """

    if Path(executable).name.lower().startswith(("pvengine", "povwin")):
        return (executable, "/NR", "/RENDER", ini_name, "/EXIT")
    return (executable, ini_name)


def _hidden_windows_process_kwargs() -> dict[str, object]:
    """Return subprocess options that hide the POV-Ray application on Windows."""
    if sys.platform != "win32":
        return {}

    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return {
        "startupinfo": startupinfo,
        "creationflags": subprocess.CREATE_NO_WINDOW,
    }
