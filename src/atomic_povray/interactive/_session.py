"""Interactive rendering session and public constructor."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import replace
from html import escape
from pathlib import Path
from typing import Any

from ..backends.povray_sdl import RenderConfig
from ..model import GeometryModel
from ..primitives import Primitive
from ..scene import Scene
from ..styling import StyleConfig, apply_styles
from ._control import Control
from ._registry import (
    _ControlSpec,
    _expand_control_namespace,
    _get_control_spec,
)
from ._rendering import InteractiveRenderResult, _LatestRenderController
from ._state import _initial_state, _values_equal
from ._widgets import _WidgetMixin


_DEPTH_SHADING_PREFIX = "style.depth_shading."
_DEPTH_SHADING_ENABLED = f"{_DEPTH_SHADING_PREFIX}enabled"
_CAMERA_ANGLE = "camera.angle"
_CAMERA_ANGLE_OVERRIDE = "camera.angle_override"


def _include_depth_shading_toggle(controls: list[Control]) -> list[Control]:
    """Add the enabled toggle before the first depth-shading field."""

    if any(control.name == _DEPTH_SHADING_ENABLED for control in controls):
        return controls
    for index, control in enumerate(controls):
        if control.name.startswith(_DEPTH_SHADING_PREFIX):
            return [
                *controls[:index],
                Control(_DEPTH_SHADING_ENABLED),
                *controls[index:],
            ]
    return controls


def _include_angle_override(controls: list[Control]) -> list[Control]:
    """Add the explicit-angle toggle before the numeric angle control."""

    if any(control.name == _CAMERA_ANGLE_OVERRIDE for control in controls):
        return controls
    for index, control in enumerate(controls):
        if control.name == _CAMERA_ANGLE:
            return [
                *controls[:index],
                Control(_CAMERA_ANGLE_OVERRIDE),
                *controls[index:],
            ]
    return controls


class InteractiveRenderSession(_WidgetMixin):
    """State and notebook UI for a curated set of scene/style controls.

    Create sessions with :func:`interactive_render` rather than calling
    this constructor directly. The session keeps the original scene and
    style configuration, accumulates control changes on top of them, and
    renders previews asynchronously, discarding superseded pending
    requests. Geometry is never rebuilt; style changes reapply styling
    to the stored geometry.

    Parameters
    ----------
    scene
        Scene to refine.
    output
        Image path used by :meth:`render_full`.
    render_config
        Settings for full-quality renders.
    controls
        Control names, namespace prefixes, or :class:`Control` objects
        to show; see :meth:`set_controls`.
    geometry
        Geometry used to restyle the scene. Required for ``style.*``
        controls.
    style_config
        Style configuration used to restyle ``geometry``.
    extra_primitives
        Primitives appended after the restyled primitives.
    preview_config
        Settings for preview renders.
    debounce_s
        Delay in seconds before a queued preview starts.
    max_wait_s
        Maximum delay in seconds since the first pending request before
        a preview starts despite further changes.
    display_width
        Displayed image width in pixels.
    build_ui
        Whether to build the ipywidgets UI immediately.

    Attributes
    ----------
    output
        Image path used by :meth:`render_full`.
    render_config
        Settings for full-quality renders.
    preview_config
        Settings for preview renders.
    last_preview_result
        Most recent completed preview, or ``None``.
    last_full_result
        Most recent completed full-quality render, or ``None``.
    last_error
        Message of the most recent render failure, or ``None``.
    ui
        Top-level widget once the UI is built, otherwise ``None``.
    """

    def __init__(
        self,
        scene: Scene,
        output: str | Path,
        render_config: RenderConfig,
        *,
        controls: Iterable[str | Control],
        geometry: GeometryModel | None,
        style_config: StyleConfig | None,
        extra_primitives: tuple[Primitive, ...],
        preview_config: RenderConfig,
        debounce_s: float,
        max_wait_s: float,
        display_width: int,
        build_ui: bool,
    ) -> None:
        self.output = Path(output)
        self.render_config = render_config
        self.preview_config = preview_config
        self.geometry = geometry
        self.extra_primitives = extra_primitives
        self._base_state = _initial_state(scene, style_config)
        self._state = self._base_state
        self._controls: tuple[Control, ...] = ()
        self._value_specs: dict[str, _ControlSpec] = {}
        self.last_preview_result: InteractiveRenderResult | None = None
        self.last_full_result: InteractiveRenderResult | None = None
        self.last_error: str | None = None
        self._widgets: Any = None
        self._links: list[Any] = []
        self._control_widgets: dict[str, Any] = {}
        self.ui: Any = None
        self.image: Any = None
        self.status: Any = None
        self._controls_box: Any = None
        self._display_width = display_width
        self._controller = _LatestRenderController(
            output=self.output,
            on_result=self._publish,
            on_status=self._set_status,
            debounce_s=debounce_s,
            max_wait_s=max_wait_s,
        )
        self.set_controls(controls, render=False)
        if build_ui:
            self._ensure_ui()

    @property
    def controls(self) -> tuple[Control, ...]:
        """Visible controls after namespace expansion, in display order.

        Includes automatically inserted ``camera.angle_override`` and
        ``style.depth_shading.enabled`` toggles.
        """
        return self._controls

    @property
    def scene(self) -> Scene:
        """Current scene with all accumulated changes applied.

        When geometry and a style configuration are available, the
        primitives are restyled from the current style configuration and
        followed by the session's extra primitives.
        """
        return self._build_scene()

    @property
    def style_config(self) -> StyleConfig | None:
        """Current style configuration with accumulated style changes."""
        return self._state.style_config

    @property
    def values(self) -> dict[str, Any]:
        """Cumulative overrides that differ from the initial state.

        Changes remain recorded when their controls are hidden by
        :meth:`set_controls`. A derived ``camera.angle`` is omitted while
        no explicit camera angle is set. Pass the result to
        :func:`apply_interactive_values` to reproduce the changes.
        """
        values: dict[str, Any] = {}
        for name, spec in self._value_specs.items():
            if not spec.applicable(self._base_state):
                continue
            base = spec.getter(self._base_state)
            current = spec.getter(self._state)
            if name == _CAMERA_ANGLE and self._state.scene.camera.angle is None:
                continue
            if not _values_equal(base, current):
                values[name] = current
        return values

    def _build_scene(self) -> Scene:
        scene = self._state.scene
        if self._state.style_config is None:
            return scene
        if self.geometry is None:
            return scene
        styled = apply_styles(self.geometry, self._state.style_config)
        return replace(
            scene,
            primitives=(*styled.primitives, *self.extra_primitives),
        )

    def set_value(self, name: str, value: Any, *, render: bool = True) -> None:
        """Set one registered value; useful for programmatic refinement/tests.

        The control need not be visible.

        Parameters
        ----------
        name
            Registered control name, including indexed light names such
            as ``"scene.lights[0].intensity"``.
        value
            New value; validated and coerced by the control.
        render
            Whether to queue a preview. Previews are only queued once the
            UI has been built.

        Raises
        ------
        ValueError
            If the name is unknown or not applicable, a ``style.*``
            control is used without geometry, or the value is out of
            range.
        TypeError
            If the value has the wrong type for the control.
        """

        spec = _get_control_spec(name)
        if not spec.applicable(self._state):
            raise ValueError(f"control {name!r} is not applicable to this session")
        if name.startswith("style.") and self.geometry is None:
            raise ValueError("style controls require geometry")
        self._state = spec.setter(self._state, spec.coerce(value))
        self._value_specs[name] = spec
        if self.ui is not None:
            self._refresh_conditional_controls()
        if render and self.ui is not None:
            self._request_preview()

    def set_controls(
        self,
        controls: Iterable[str | Control],
        *,
        render: bool = True,
    ) -> None:
        """Replace visible controls without discarding accumulated changes.

        String entries may be leaf names or namespace prefixes such as
        ``"camera"``, ``"scene.light"``, or ``"scene.lights[0]"``, which
        expand to their applicable leaf controls. Duplicates keep their
        first occurrence. ``camera.angle_override`` and
        ``style.depth_shading.enabled`` toggles are inserted before the
        controls they gate.

        Parameters
        ----------
        controls
            Control names, namespace prefixes, or :class:`Control`
            objects.
        render
            Whether to queue a preview when the UI exists.

        Raises
        ------
        ValueError
            If a name is unknown, a namespace has no applicable controls,
            a control is not applicable, a ``style.*`` control is used
            without geometry, or a :class:`Control` has a non-positive
            ``step`` or ``min`` not smaller than ``max``.
        TypeError
            If an entry is neither a string nor a :class:`Control`.
        """

        requested: list[Control] = []
        for value in controls:
            if isinstance(value, str):
                try:
                    _get_control_spec(value)
                except ValueError:
                    expanded = _expand_control_namespace(value, self._state)
                    if expanded is None:
                        raise ValueError(
                            f"unknown interactive control {value!r}; "
                            "use available_controls() to inspect supported names"
                        ) from None
                    if not expanded:
                        raise ValueError(
                            f"control namespace {value!r} has no controls "
                            "applicable to this session"
                        )
                    requested.extend(Control(name) for name in expanded)
                    continue
                control = Control(value)
            else:
                control = value
            if not isinstance(control, Control):
                raise TypeError("controls must contain strings or Control objects")
            requested.append(control)

        resolved: list[Control] = []
        controls_with_toggles = _include_angle_override(
            _include_depth_shading_toggle(requested)
        )
        seen: set[str] = set()
        for control in controls_with_toggles:
            if control.name in seen:
                continue
            seen.add(control.name)
            try:
                spec = _get_control_spec(control.name)
            except ValueError:
                raise ValueError(
                    f"unknown interactive control {control.name!r}; "
                    "use available_controls() to inspect supported names"
                ) from None
            if not spec.applicable(self._state):
                raise ValueError(
                    f"control {control.name!r} is not applicable to this session"
                )
            if control.name.startswith("style.") and self.geometry is None:
                raise ValueError(
                    f"control {control.name!r} requires geometry and style_config"
                )
            if control.step is not None and control.step <= 0:
                raise ValueError(f"{control.name} step must be positive")
            if control.min is not None and control.max is not None:
                if control.min >= control.max:
                    raise ValueError(
                        f"{control.name} min must be smaller than max"
                    )
            resolved.append(control)
        self._controls = tuple(resolved)
        if self.ui is not None:
            self._rebuild_controls_ui()
            if render:
                self._request_preview()

    def as_python(self) -> str:
        """Return cumulative overrides as copyable Python source.

        The code defines ``INTERACTIVE_VALUES`` from :attr:`values` and
        applies it with :func:`apply_interactive_values`, assuming that
        ``scene`` and ``style_config`` variables already exist.

        Returns
        -------
        str
            Python source ending with a newline.
        """

        lines = [
            "from atomic_povray import Color, apply_interactive_values",
            "",
            "INTERACTIVE_VALUES = {",
        ]
        for name, value in self.values.items():
            lines.append(f"    {name!r}: {value!r},")
        lines.extend(
            [
                "}",
                "scene, style_config = apply_interactive_values(",
                "    scene=scene,",
                "    style_config=style_config,",
                "    values=INTERACTIVE_VALUES,",
                ")",
            ]
        )
        return "\n".join(lines) + "\n"



    def _request_preview(self, *, immediate: bool = False) -> None:
        self._controller.request(
            self._build_scene(),
            self.preview_config,
            immediate=immediate,
        )

    def render_full(self) -> int:
        """Queue a full-quality render using the original RenderConfig.

        The render starts without debounce delay, writes the image to
        :attr:`output`, and keeps the ``.pov`` and ``.ini`` files beside
        it. It must be called while an asyncio event loop is running,
        as in a notebook.

        Returns
        -------
        int
            Request number of the queued render.
        """

        return self._controller.request(
            self._build_scene(),
            self.render_config,
            full_quality=True,
            immediate=True,
        )

    async def cancel(self) -> None:
        """Drop pending requests and stop a running POV-Ray process."""
        await self._controller.cancel()

    def _publish(self, result: InteractiveRenderResult) -> None:
        if result.timings.full_quality:
            self.last_full_result = result
        else:
            self.last_preview_result = result
        if self.image is not None:
            self.image.value = result.png

    def _set_status(self, message: str) -> None:
        self.last_error = self._controller.last_error
        if self.status is None:
            return
        lower = message.lower()
        if "failed" in lower:
            color = "#b42318"
        elif any(word in lower for word in ("rendering", "queued", "pending", "stale")):
            color = "#b54708"
        elif "cancel" in lower:
            color = "#667085"
        else:
            color = "#027a48"
        self.status.value = (
            f'<span style="color:{color}">●</span> {escape(message)}'
        )

    def display(self) -> None:
        """Display the session UI and immediately queue its first preview."""

        self._ensure_ui()
        from IPython.display import display

        display(self.ui)
        self._request_preview(immediate=True)



def interactive_render(
    scene: Scene,
    output: str | Path,
    render_config: RenderConfig | None = None,
    *,
    controls: Iterable[str | Control],
    geometry: GeometryModel | None = None,
    style_config: StyleConfig | None = None,
    extra_primitives: tuple[Primitive, ...] = (),
    preview_config: RenderConfig | None = None,
    quality: int | None = None,
    debounce_s: float = 0.12,
    max_wait_s: float = 0.30,
    display_width: int = 480,
    show: bool = True,
) -> InteractiveRenderSession:
    """Create a notebook session for selected scene/style variables.

    Scene and camera controls need only ``scene``. Style controls additionally
    require the original ``geometry`` and ``style_config`` so styling can be
    reapplied without rebuilding geometry. ``quality`` overrides the preview
    quality without changing its other reduced settings.

    Without ``preview_config``, previews copy ``render_config`` with a
    width of at most 480 px (keeping the aspect ratio), quality at most
    3, antialiasing off, and the POV-Ray display off. A supplied
    ``preview_config`` is used as given, except that its display is
    always switched off.

    Parameters
    ----------
    scene
        Scene to refine.
    output
        Image path for full-quality renders.
    render_config
        Settings for full-quality renders. Defaults to
        ``RenderConfig()``.
    controls
        Control names, namespace prefixes such as ``"camera"`` or
        ``"scene.lights[0]"``, or :class:`Control` objects; see
        :func:`available_controls`.
    geometry
        Geometry used to restyle the scene; required for ``style.*``
        controls.
    style_config
        Style configuration used to restyle ``geometry``.
    extra_primitives
        Primitives appended after restyled primitives, for example
        externally generated content.
    preview_config
        Settings for preview renders. Derived from ``render_config`` by
        default.
    quality
        Preview quality overriding the derived or supplied preview
        setting.
    debounce_s
        Delay in seconds before a queued preview starts.
    max_wait_s
        Maximum delay in seconds before a preview starts while changes
        keep arriving.
    display_width
        Displayed image width in pixels.
    show
        Whether to build and display the UI immediately and queue the
        first preview.

    Returns
    -------
    InteractiveRenderSession
        The new session.

    Raises
    ------
    ValueError
        If a control is unknown, not applicable, or requires missing
        geometry, or a :class:`Control` has invalid limits.
    TypeError
        If a control entry is neither a string nor a :class:`Control`.
    """

    render_config = render_config or RenderConfig()
    if preview_config is None:
        preview_width = min(480, render_config.width)
        preview_height = max(
            1, round(preview_width * render_config.height / render_config.width)
        )
        preview_config = replace(
            render_config,
            width=preview_width,
            height=preview_height,
            quality=(
                min(3, render_config.quality) if quality is None else quality
            ),
            antialias=False,
            display=False,
            radiosity=None,
        )
    else:
        preview_overrides = {}
        if preview_config.display:
            preview_overrides["display"] = False
        if quality is not None:
            preview_overrides["quality"] = quality
        if preview_overrides:
            preview_config = replace(preview_config, **preview_overrides)
    session = InteractiveRenderSession(
        scene,
        output,
        render_config,
        controls=controls,
        geometry=geometry,
        style_config=style_config,
        extra_primitives=extra_primitives,
        preview_config=preview_config,
        debounce_s=debounce_s,
        max_wait_s=max_wait_s,
        display_width=display_width,
        build_ui=show,
    )
    if show:
        session.display()
    return session
