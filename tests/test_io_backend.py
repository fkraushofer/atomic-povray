from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from atomic_povray import (
    DEFAULT_PROFILE,
    Background,
    Camera,
    Color,
    Fog,
    Material,
    Radiosity,
    RenderConfig,
    SpherePrimitive,
    make_scene,
    load_structure,
    render_scene,
    scene_to_sdl,
    write_ini,
    write_scene,
)


def _empty_scene():
    return make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
    )


def _sdl_vector(text: str, name: str) -> tuple[float, float, float]:
    prefix = f"  {name} <"
    line = next(line for line in text.splitlines() if line.startswith(prefix))
    values = line.removeprefix(prefix).removesuffix(">").split(", ")
    return tuple(float(value) for value in values)


def test_legacy_povin_is_explicitly_rejected():
    with pytest.raises(ValueError, match=r"\.povin"):
        load_structure("legacy.povin")


def test_write_empty_scene(tmp_path: Path):
    scene = make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
        background=Background(Color(1.0, 1.0, 1.0)),
    )
    output = write_scene(scene, tmp_path / "scene.pov", width=1600, height=900)
    text = output.read_text(encoding="utf-8")
    assert output.exists()
    assert "angle 90" in text
    assert "camera {" in text
    assert "location <0, -10, 0>" in text
    assert "direction <0, 1, 0>" in text
    assert "look_at" not in text
    assert "sky" not in text


@pytest.mark.parametrize(
    ("direction", "up", "expected_direction", "expected_right", "expected_up"),
    (
        (
            (0.0, 0.0, -100.0),
            (0.0, 1.0, 0.0),
            (0.0, 0.0, -1.0),
            (25.0, 0.0, 0.0),
            (0.0, 18.75, 0.0),
        ),
        (
            (0.0, 100.0, 0.0),
            (0.0, 0.0, 1.0),
            (0.0, 1.0, 0.0),
            (25.0, 0.0, 0.0),
            (0.0, 0.0, 18.75),
        ),
    ),
)
def test_orthographic_camera_preserves_world_space_up_direction(
    direction, up, expected_direction, expected_right, expected_up
):
    camera = Camera.orthographic(
        direction=direction,
        target=(5.0, 0.0, 25.5),
        up=up,
        width=25.0,
    )

    text = scene_to_sdl(make_scene((), camera=camera), aspect_ratio=4 / 3)

    assert _sdl_vector(text, "direction") == pytest.approx(expected_direction)
    assert _sdl_vector(text, "right") == pytest.approx(expected_right)
    assert _sdl_vector(text, "up") == pytest.approx(expected_up)
    assert "look_at" not in text
    assert "sky" not in text


def test_camera_location_follows_target_with_fixed_direction():
    camera = Camera.orthographic(
        direction=(0.0, 20.0, 5.0),
        target=(3.0, 4.0, 5.0),
    )

    assert camera.location == pytest.approx((3.0, -16.0, 0.0))

    moved = Camera.orthographic(
        direction=camera.direction,
        target=(8.0, 9.0, 10.0),
    )
    assert moved.location == pytest.approx((8.0, -11.0, 5.0))


def test_perspective_width_matches_orthographic_framing_at_target():
    camera = Camera.perspective(
        direction=(0.0, 10.0, 0.0),
        target=(0.0, 0.0, 0.0),
        up=(0.0, 0.0, 1.0),
        width=10.0,
    )

    assert camera.angle is None
    assert camera.effective_angle == pytest.approx(53.1301023542)
    text = scene_to_sdl(make_scene((), camera=camera))
    assert "angle 53.1301" in text
    assert text.index("direction <0, 1, 0>") < text.index("angle 53.1301")
    assert text.index("right <1.33333333, 0, 0>") < text.index("angle 53.1301")


def test_explicit_perspective_angle_overrides_width():
    camera = Camera.perspective(
        direction=(0.0, 10.0, 0.0),
        target=(0.0, 0.0, 0.0),
        up=(0.0, 0.0, 1.0),
        width=10.0,
        angle=35.0,
    )

    assert camera.effective_angle == pytest.approx(35.0)
    assert "angle 35" in scene_to_sdl(make_scene((), camera=camera))


@pytest.mark.parametrize("quality", (-1, 12))
def test_render_quality_is_validated(quality: int):
    with pytest.raises(ValueError, match="quality"):
        RenderConfig(quality=quality)


@pytest.mark.parametrize("max_trace_level", (0, -1))
def test_max_trace_level_must_be_positive(max_trace_level: int):
    with pytest.raises(ValueError, match="max_trace_level"):
        RenderConfig(max_trace_level=max_trace_level)


def test_max_trace_level_and_additional_pov_are_written_to_sdl():
    scene = make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
    )

    text = scene_to_sdl(
        scene,
        max_trace_level=20,
        additional_pov="#declare Custom_Value = 3;\n",
    )

    assert "  max_trace_level 20\n}" in text
    assert "}\n\n#declare Custom_Value = 3;\n\ncamera {" in text



def test_radiosity_preset_is_written_inside_global_settings():
    scene = make_scene(
        (
            SpherePrimitive(
                center=(0.0, 0.0, 0.0),
                radius=1.0,
                material=Material(Color(1.0, 0.0, 0.0), ambient=0.0),
            ),
        ),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
    )

    text = scene_to_sdl(scene, radiosity=Radiosity())

    assert """  radiosity {
    pretrace_start 0.08
    pretrace_end 0.01
    count 100
    error_bound 0.5
    recursion_limit 2
  }
}""" in text


def test_radiosity_warns_for_nonzero_material_ambient_but_writes_scene():
    scene = make_scene(
        (
            SpherePrimitive(
                center=(0.0, 0.0, 0.0),
                radius=1.0,
                material=Material(Color(1.0, 0.0, 0.0)),
            ),
        ),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
    )

    with pytest.warns(UserWarning, match=r"ambient != 0"):
        text = scene_to_sdl(scene, radiosity=Radiosity())

    assert "radiosity {" in text
    assert "sphere {" in text



def test_radiosity_skips_ambient_warning_when_ambient_light_is_zero(recwarn):
    scene = make_scene(
        (
            SpherePrimitive(
                center=(0.0, 0.0, 0.0),
                radius=1.0,
                material=Material(Color(1.0, 0.0, 0.0)),
            ),
        ),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
        ambient_light=0,
    )

    text = scene_to_sdl(scene, radiosity=Radiosity())

    assert not recwarn
    assert "ambient_light rgb <0, 0, 0>" in text
    assert "radiosity {" in text


@pytest.mark.parametrize(
    ("kwargs", "message"),
    (
        ({"pretrace_end": 0.09, "pretrace_start": 0.08}, "pretrace_end"),
        ({"count": 0}, "count"),
        ({"error_bound": 0.0}, "error_bound"),
        ({"recursion_limit": 21}, "recursion_limit"),
    ),
)
def test_radiosity_parameters_are_validated(kwargs, message):
    with pytest.raises((TypeError, ValueError), match=message):
        Radiosity(**kwargs)


def test_additional_ini_is_appended(tmp_path: Path):
    ini = write_ini(
        tmp_path / "scene.pov",
        tmp_path / "scene.png",
        RenderConfig(additional_ini="Max_Image_Buffer_Memory=1024\n"),
    )

    assert ini.read_text(encoding="utf-8").endswith(
        "Output_Alpha=Off\nMax_Image_Buffer_Memory=1024\n"
    )


def test_constant_fog_is_written_to_sdl():
    scene = make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
        fog=Fog(
            distance=25.0,
            color=Color(0.9, 0.8, 0.7),
        ),
    )

    text = scene_to_sdl(scene)

    assert "fog {" in text
    assert "fog_type 1" in text
    assert "distance 25" in text
    assert "  color rgb <0.9, 0.8, 0.7>" in text


def test_render_warns_when_quality_disables_fog(tmp_path: Path, monkeypatch):
    scene = make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
        fog=Fog(distance=25.0),
    )
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(stdout="", stderr=""),
    )

    with pytest.warns(UserWarning, match="fog requires quality 9 or higher"):
        render_scene(
            scene,
            tmp_path / "fog.png",
            RenderConfig(quality=3),
        )


def test_render_runs_in_output_directory_and_can_clean_up(
    tmp_path: Path, monkeypatch
):
    scene = make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
    )
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(stdout="done", stderr="")

    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.run",
        fake_run,
    )
    output = tmp_path / "output" / "scene.png"

    result = render_scene(
        scene,
        output,
        RenderConfig(executable="pvengine64.exe"),
        cleanup=True,
    )

    command, kwargs = calls[0]
    assert command == ("pvengine64.exe", "/NR", "/RENDER", "scene.ini", "/EXIT")
    assert kwargs["cwd"] == output.parent.resolve()
    assert result.image_path == output
    assert not result.scene_path.exists()
    assert not result.ini_path.exists()


def test_render_hides_windows_process_when_display_is_off(tmp_path: Path, monkeypatch):
    scene = _empty_scene()
    calls = []

    class FakeStartupInfo:
        dwFlags = 0
        wShowWindow = None

    monkeypatch.setattr("atomic_povray.backends.povray_sdl.sys.platform", "win32")
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.STARTUPINFO", FakeStartupInfo,
        raising=False,
    )
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.STARTF_USESHOWWINDOW", 1,
        raising=False,
    )
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.SW_HIDE", 0,
        raising=False,
    )
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.CREATE_NO_WINDOW", 8,
        raising=False,
    )
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.run",
        lambda command, **kwargs: (
            calls.append((command, kwargs))
            or SimpleNamespace(stdout="", stderr="")
        ),
    )

    render_scene(
        scene,
        tmp_path / "scene.png",
        RenderConfig(executable="pvengine64.exe", display=False),
    )

    _, kwargs = calls[0]
    assert kwargs["creationflags"] == 8
    assert kwargs["startupinfo"].dwFlags == 1
    assert kwargs["startupinfo"].wShowWindow == 0


def test_render_keeps_windows_process_visible_when_display_is_on(
    tmp_path: Path, monkeypatch
):
    scene = _empty_scene()
    calls = []
    monkeypatch.setattr("atomic_povray.backends.povray_sdl.sys.platform", "win32")
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.run",
        lambda command, **kwargs: (
            calls.append((command, kwargs))
            or SimpleNamespace(stdout="", stderr="")
        ),
    )

    render_scene(
        scene,
        tmp_path / "scene.png",
        RenderConfig(executable="pvengine64.exe", display=True),
    )

    _, kwargs = calls[0]
    assert "startupinfo" not in kwargs
    assert "creationflags" not in kwargs


def test_render_display_off_has_no_process_flags_outside_windows(
    tmp_path: Path, monkeypatch
):
    scene = _empty_scene()
    calls = []
    monkeypatch.setattr("atomic_povray.backends.povray_sdl.sys.platform", "linux")
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.run",
        lambda command, **kwargs: (
            calls.append((command, kwargs))
            or SimpleNamespace(stdout="", stderr="")
        ),
    )

    render_scene(scene, tmp_path / "scene.png", RenderConfig(display=False))

    _, kwargs = calls[0]
    assert "startupinfo" not in kwargs
    assert "creationflags" not in kwargs


def test_render_keeps_intermediate_files_after_failure(tmp_path: Path, monkeypatch):
    scene = make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
    )

    def fail(*args, **kwargs):
        raise RuntimeError("render failed")

    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.run",
        fail,
    )
    output = tmp_path / "output" / "scene.png"

    with pytest.raises(RuntimeError, match="render failed"):
        render_scene(scene, output, RenderConfig(), cleanup=True)

    assert output.with_suffix(".pov").exists()
    assert output.with_suffix(".ini").exists()


@pytest.mark.parametrize("distance", (0.0, -1.0, float("inf"), float("nan")))
def test_fog_distance_is_positive_and_finite(distance):
    with pytest.raises(ValueError, match="fog distance"):
        Fog(distance=distance)


def _profile_with_render(**render_values):
    return replace(
        DEFAULT_PROFILE,
        render=replace(DEFAULT_PROFILE.render, **render_values),
    )


_PROFILE_ENABLED_OPTIONALS = dict(
    antialias_threshold=0.05,
    sampling_method=2,
    display_gamma=2.2,
    file_gamma=2.2,
    max_trace_level=12,
    radiosity=Radiosity(count=50),
    additional_pov="// profile pov",
    additional_ini="Max_Image_Buffer_Memory=1024",
)


def test_render_config_unset_optionals_use_profile_values():
    profile = _profile_with_render(**_PROFILE_ENABLED_OPTIONALS)

    config = RenderConfig(profile=profile)

    for name, value in _PROFILE_ENABLED_OPTIONALS.items():
        assert getattr(config, name) == value


def test_render_config_explicit_none_disables_profile_optionals(tmp_path: Path):
    profile = _profile_with_render(**_PROFILE_ENABLED_OPTIONALS)
    disabled = {name: None for name in _PROFILE_ENABLED_OPTIONALS}

    config = RenderConfig(profile=profile, **disabled)

    for name in _PROFILE_ENABLED_OPTIONALS:
        assert getattr(config, name) is None
    ini = write_ini(tmp_path / "scene.pov", tmp_path / "scene.png", config)
    values = ini.read_text(encoding="utf-8")
    for key in (
        "Antialias_Threshold",
        "Sampling_Method",
        "Display_Gamma",
        "File_Gamma",
        "Max_Image_Buffer_Memory",
    ):
        assert key not in values


def test_render_config_replace_with_none_disables_profile_radiosity():
    profile = _profile_with_render(radiosity=Radiosity())
    config = RenderConfig(profile=profile)

    preview = replace(config, radiosity=None)

    assert config.radiosity == Radiosity()
    assert preview.radiosity is None


def test_render_config_none_for_required_values_still_uses_profile():
    profile = _profile_with_render(width=321, height=123, quality=7)

    config = RenderConfig(profile=profile, width=None, height=None, quality=None)

    assert (config.width, config.height, config.quality) == (321, 123, 7)


def test_scene_to_sdl_unset_uses_profile_and_none_disables():
    profile = _profile_with_render(
        max_trace_level=12,
        radiosity=Radiosity(),
        additional_pov="// profile pov",
    )
    scene = _empty_scene()

    from_profile = scene_to_sdl(scene, profile=profile)
    disabled = scene_to_sdl(
        scene,
        profile=profile,
        max_trace_level=None,
        radiosity=None,
        additional_pov=None,
    )

    assert "max_trace_level 12" in from_profile
    assert "radiosity {" in from_profile
    assert "// profile pov" in from_profile
    assert "max_trace_level" not in disabled
    assert "radiosity" not in disabled
    assert "// profile pov" not in disabled


def test_render_scene_writes_sdl_with_config_profile(tmp_path: Path, monkeypatch):
    profile = _profile_with_render(
        width=400,
        height=100,
        povray_version="3.8",
        additional_pov="// profile pov",
    )
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(stdout="", stderr=""),
    )

    result = render_scene(
        _empty_scene(),
        tmp_path / "scene.png",
        RenderConfig(profile=profile),
    )

    text = result.scene_path.read_text(encoding="utf-8")
    assert text == scene_to_sdl(_empty_scene(), profile=profile)
    assert text.startswith("#version 3.8;")
    assert "// profile pov" in text


def test_render_scene_disables_profile_radiosity_with_explicit_none(
    tmp_path: Path, monkeypatch
):
    profile = _profile_with_render(radiosity=Radiosity())
    monkeypatch.setattr(
        "atomic_povray.backends.povray_sdl.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(stdout="", stderr=""),
    )

    enabled = render_scene(
        _empty_scene(), tmp_path / "on.png", RenderConfig(profile=profile)
    )
    disabled = render_scene(
        _empty_scene(),
        tmp_path / "off.png",
        RenderConfig(profile=profile, radiosity=None),
    )

    assert "radiosity {" in enabled.scene_path.read_text(encoding="utf-8")
    assert "radiosity" not in disabled.scene_path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("color", "expected"),
    [
        (Color(1.0, 1.0, 1.0), "background { color rgb <1, 1, 1> }"),
        (
            Color(1.0, 1.0, 1.0, alpha=0.0),
            "background { color rgbt <1, 1, 1, 1> }",
        ),
        (
            Color(0.2, 0.3, 0.4, alpha=0.25),
            "background { color rgbt <0.2, 0.3, 0.4, 0.75> }",
        ),
        (
            Color(0.2, 0.3, 0.4, filter=0.5),
            "background { color rgbf <0.2, 0.3, 0.4, 0.5> }",
        ),
    ],
)
def test_background_alpha_is_written_as_transmit(color, expected):
    scene = make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
        background=Background(color),
    )

    assert expected in scene_to_sdl(scene)


def test_fog_alpha_and_filter_are_written_separately():
    scene = make_scene(
        (),
        camera=Camera.perspective(
            direction=(0.0, 10.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
        ),
        fog=Fog(distance=5.0, color=Color(0.9, 0.8, 0.7, alpha=0.6, filter=0.2)),
    )

    assert "  color rgbft <0.9, 0.8, 0.7, 0.2, 0.4>" in scene_to_sdl(scene)
