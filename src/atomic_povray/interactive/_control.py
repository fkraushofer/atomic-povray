"""Generic declarations for registered interactive controls."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ControlKind = Literal["boolean", "choice", "color", "number", "vector"]


@dataclass(frozen=True, init=False)
class Control:
    """Override presentation defaults for one registered interactive control.

    Pass instances in the ``controls`` argument of
    :func:`interactive_render` or
    :meth:`InteractiveRenderSession.set_controls` in place of a plain
    control name. A ``Control`` always names one leaf control; namespace
    names such as ``"camera"`` are only expanded when given as strings.
    Unset attributes keep the registered defaults.

    Parameters
    ----------
    name
        Registered control name, for example ``"camera.width"``; see
        :func:`available_controls`.
    min, max
        Slider range shown for a numeric control. This does not change
        the value validation of the registered control. When both are
        given, ``min`` must be smaller than ``max``.
    step
        Positive slider step for a numeric control.
    label
        Widget label replacing the registered label.
    """

    name: str
    min: float | None
    max: float | None
    step: float | None
    label: str | None

    def __init__(
        self,
        name: str,
        *,
        min: float | None = None,
        max: float | None = None,
        step: float | None = None,
        label: str | None = None,
    ) -> None:
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "min", min)
        object.__setattr__(self, "max", max)
        object.__setattr__(self, "step", step)
        object.__setattr__(self, "label", label)



__all__ = ["Control"]
