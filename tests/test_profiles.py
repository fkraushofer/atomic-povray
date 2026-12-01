"""Tests for reusable user profiles and their override precedence."""

from dataclasses import FrozenInstanceError, replace

import pytest
from ase import Atoms

from atomic_povray import (
    DEFAULT_PROFILE,
    AtomKey,
    AtomStyle,
    AtomStyleOverride,
    Background,
    BondRule,
    Camera,
    Color,
    CoordinationStyleRule,
    ElementOverride,
    Radiosity,
    RenderConfig,
    StructureModel,
    StyleConfig,
    apply_styles,
    build_geometry,
    get_default_bonds,
    get_default_light,
    make_scene,
    resolve_atom_styles,
)
from atomic_povray.defaults import default_atom_color, default_atom_radius
from atomic_povray.primitives import SpherePrimitive


def test_profiles_are_immutable_and_replacement_is_independent():
    custom = replace(
        DEFAULT_PROFILE,
        render=replace(DEFAULT_PROFILE.render, quality=3),
    )

    assert DEFAULT_PROFILE.render.quality == 5
    assert custom.render.quality == 3
    with pytest.raises(FrozenInstanceError):
        custom.render.quality = 7
    with pytest.raises(TypeError):
        custom.style.element_overrides["Fe"] = ElementOverride(radius=0.7)


def test_geometry_profile_changes_bond_and_hydrogen_cutoffs():
    profile = replace(
        DEFAULT_PROFILE,
        geometry=replace(
            DEFAULT_PROFILE.geometry,
            bond_scale=1.1,
            hydrogen_bond_max=2.4,
        ),
    )
    rules = get_default_bonds(Atoms("OH"), profile=profile, print_table=False)

    covalent = rules["default:covalent:O-H"]
    hydrogen = rules["default:hydrogen:O-H"]
    assert covalent.max_distance == pytest.approx(
        1.1 * (default_atom_radius("O") + default_atom_radius("H"))
    )
    assert hydrogen.max_distance == pytest.approx(2.4)

    explicit = get_default_bonds(
        Atoms("OH"), profile=profile, bond_scale=1.05, print_table=False
    )
    assert explicit["default:covalent:O-H"].max_distance == pytest.approx(
        1.05 * (default_atom_radius("O") + default_atom_radius("H"))
    )


def test_element_overrides_fall_back_field_by_field_and_scene_wins():
    custom_color = Color(0.1, 0.2, 0.9)
    profile = replace(
        DEFAULT_PROFILE,
        style=replace(
            DEFAULT_PROFILE.style,
            element_overrides={"Fe": ElementOverride(color=custom_color)},
        ),
    )

    profiled = StyleConfig(profile=profile).atom_style("Fe")
    assert profiled.color == custom_color
    assert profiled.radius == pytest.approx(default_atom_radius("Fe"))

    scene_override = StyleConfig(
        profile=profile,
        elements={"Fe": AtomStyle(radius=0.7)},
    ).atom_style("Fe")
    assert scene_override.radius == pytest.approx(0.7)
    assert scene_override.color == custom_color

    oxygen = StyleConfig(profile=profile).atom_style("O")
    assert oxygen.color == default_atom_color("O")
    assert oxygen.radius == pytest.approx(default_atom_radius("O"))


def test_style_profile_controls_presets_finishes_and_hydrogen_bonds():
    profile = replace(
        DEFAULT_PROFILE,
        style=replace(
            DEFAULT_PROFILE.style,
            atom_size_scale=0.55,
            bond_radius=0.12,
            hydrogen_bond_radius=0.07,
            hydrogen_bond_segments=6,
        ),
    )
    styles = StyleConfig(profile=profile)

    assert styles.atom_size_scale == pytest.approx(0.55)
    assert styles.default_bond.radius == pytest.approx(0.12)
    hydrogen = styles.bond_style("default:hydrogen:O-H")
    assert hydrogen.radius == pytest.approx(0.07)
    assert hydrogen.segments == 6

    explicit = StyleConfig(
        profile=profile,
        preset_style="space_filling",
        atom_size_scale=0.3,
        default_bond=replace(styles.default_bond, radius=0.2),
    )
    assert explicit.atom_size_scale == pytest.approx(0.3)
    assert explicit.default_bond.radius == pytest.approx(0.2)


def test_style_profile_has_independent_default_atom_size_scale():
    profile = replace(
        DEFAULT_PROFILE,
        style=replace(DEFAULT_PROFILE.style, atom_size_scale=0.7),
    )

    assert StyleConfig(profile=profile).atom_size_scale == pytest.approx(0.7)
    assert StyleConfig(
        profile=profile, preset_style="space_filling"
    ).atom_size_scale == pytest.approx(0.7)
    assert StyleConfig(preset_style="space_filling").atom_size_scale == pytest.approx(
        1.0
    )


def test_profile_atom_scale_multiplies_resolved_element_override_radius():
    profile = replace(
        DEFAULT_PROFILE,
        style=replace(
            DEFAULT_PROFILE.style,
            atom_size_scale=0.4,
            element_overrides={"O": ElementOverride(radius=0.35)},
        ),
    )
    styles = StyleConfig(profile=profile, preset_style="space_filling")
    styled = apply_styles(
        build_geometry(
            StructureModel(Atoms("O", positions=((0.0, 0.0, 0.0),))),
            bond_rules=(),
        ),
        styles,
    )
    sphere = next(
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, SpherePrimitive)
    )

    assert styles.atom_style("O").radius == pytest.approx(0.35)
    assert styles.atom_size_scale == pytest.approx(0.4)
    assert sphere.radius == pytest.approx(0.14)


def test_scene_and_render_profile_defaults_with_explicit_precedence():
    profile = replace(
        DEFAULT_PROFILE,
        scene=replace(
            DEFAULT_PROFILE.scene,
            camera_direction=(0.0, 10.0, 0.0),
            camera_up=(0.0, 0.0, 1.0),
            camera_width=31.0,
            light_intensity=2.5,
            background_color=Color(0.2, 0.3, 0.4),
            ambient_light=Color(0.6, 0.6, 0.6),
        ),
        render=replace(
            DEFAULT_PROFILE.render,
            width=1200,
            height=900,
            quality=3,
            antialias_threshold=0.05,
            sampling_method=2,
            display_gamma=2.0,
            file_gamma=2.0,
            radiosity=Radiosity(count=150),
        ),
    )
    camera = Camera.orthographic(
        target=(0.0, 0.0, 0.0),
        profile=profile,
    )
    light = get_default_light(camera, profile=profile)
    scene = make_scene((), camera=camera, profile=profile)
    render = RenderConfig(profile=profile)

    assert camera.width == pytest.approx(31.0)
    assert camera.direction == (0.0, 10.0, 0.0)
    assert light.intensity == pytest.approx(2.5)
    assert scene.background == Background(Color(0.2, 0.3, 0.4))
    assert scene.ambient_light == Color(0.6, 0.6, 0.6)
    assert (render.width, render.height, render.quality) == (1200, 900, 3)
    assert render.antialias_threshold == pytest.approx(0.05)
    assert render.sampling_method == 2
    assert render.display_gamma == pytest.approx(2.0)
    assert render.file_gamma == pytest.approx(2.0)
    assert render.radiosity == Radiosity(count=150)

    explicit_camera = Camera.orthographic(
        direction=(0.0, 0.0, 10.0),
        target=(0.0, 0.0, 0.0),
        width=12.0,
        profile=profile,
    )
    explicit_scene = make_scene(
        (), camera=camera, ambient_light=1.25, profile=profile
    )
    explicit_render = RenderConfig(profile=profile, quality=7)
    assert explicit_camera.width == pytest.approx(12.0)
    assert explicit_scene.ambient_light == Color(1.25, 1.25, 1.25)
    assert explicit_render.quality == 7


def _fe_o4_geometry():
    atoms = Atoms(
        "FeO4",
        positions=(
            (5.0, 5.0, 5.0),
            (6.0, 5.0, 5.0),
            (4.0, 5.0, 5.0),
            (5.0, 6.0, 5.0),
            (5.0, 4.0, 5.0),
        ),
        cell=(10.0, 10.0, 10.0),
        pbc=False,
    )
    return build_geometry(
        StructureModel(atoms),
        bond_rules=(BondRule("Fe", "O", 0.5, 1.5),),
    )


def _profile_with_rules(*rules):
    return replace(
        DEFAULT_PROFILE,
        style=replace(DEFAULT_PROFILE.style, coordination_rules=rules),
    )


def test_profile_coordination_rules_are_tuples_of_rules():
    rule = CoordinationStyleRule("Fe", 4, AtomStyleOverride(radius=0.6))
    profile = _profile_with_rules(rule)
    assert DEFAULT_PROFILE.style.coordination_rules == ()
    assert profile.style.coordination_rules == (rule,)

    from_list = replace(DEFAULT_PROFILE.style, coordination_rules=[rule])
    assert from_list.coordination_rules == (rule,)

    with pytest.raises(TypeError, match="CoordinationStyleRule"):
        replace(DEFAULT_PROFILE.style, coordination_rules=("Fe",))


def test_profile_coordination_rules_apply_above_element_styles():
    geometry = _fe_o4_geometry()
    tetrahedral = Color(0.2, 0.4, 0.8)
    profile = _profile_with_rules(
        CoordinationStyleRule(
            "Fe",
            4,
            AtomStyleOverride(color=tetrahedral),
            neighbor_elements={"O"},
        ),
        # Non-matching coordination must leave the atom untouched.
        CoordinationStyleRule(
            "Fe", 6, AtomStyleOverride(color=Color(1.0, 1.0, 0.0))
        ),
    )

    resolved = resolve_atom_styles(
        geometry,
        StyleConfig(
            profile=profile,
            elements={"Fe": AtomStyle(0.5, Color(0.8, 0.2, 0.2))},
        ),
    )

    assert resolved[AtomKey(0)].color == tetrahedral
    assert resolved[AtomKey(1)].color == default_atom_color("O")


def test_scene_coordination_rules_follow_profile_rules():
    geometry = _fe_o4_geometry()
    profile_rule = CoordinationStyleRule(
        "Fe",
        4,
        AtomStyleOverride(color=Color(0.2, 0.4, 0.8), radius=0.6),
    )
    scene_rule = CoordinationStyleRule(
        "Fe", 4, AtomStyleOverride(color=Color(0.9, 0.9, 0.1))
    )
    styles = StyleConfig(
        profile=_profile_with_rules(profile_rule),
        atom_size_scale=1.0,
        coordination_rules=(scene_rule,),
    )

    assert styles.coordination_rules == (scene_rule,)
    assert styles.all_coordination_rules == (profile_rule, scene_rule)
    resolved = resolve_atom_styles(geometry, styles)
    assert resolved[AtomKey(0)].color == Color(0.9, 0.9, 0.1)
    assert resolved[AtomKey(0)].radius == pytest.approx(0.6)


def test_replacing_style_config_does_not_duplicate_profile_rules():
    rule = CoordinationStyleRule("Fe", 4, AtomStyleOverride(radius=0.6))
    styles = StyleConfig(profile=_profile_with_rules(rule))
    replaced = replace(replace(styles, draw_bonds=False), atom_size_scale=0.5)

    assert replaced.coordination_rules == ()
    assert replaced.all_coordination_rules == (rule,)
