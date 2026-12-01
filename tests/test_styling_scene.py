from __future__ import annotations

from math import exp

from ase import Atoms
import pytest

from atomic_povray import (
    AtomStyle,
    Background,
    BondRule,
    BondStyle,
    Camera,
    Color,
    CylinderPrimitive,
    DepthShading,
    Finish,
    Material,
    PointLight,
    SpherePrimitive,
    StructureModel,
    StyleConfig,
    apply_styles,
    build_geometry,
    make_scene,
    scene_to_sdl,
)
from atomic_povray.defaults import DEFAULT_HYDROGEN_BOND_RULE_ID


def simple_geometry():
    atoms = Atoms(
        "FeO",
        positions=((0.0, 0.0, 0.0), (1.8, 0.0, 0.0)),
        cell=(10.0, 10.0, 10.0),
        pbc=False,
    )
    return build_geometry(
        StructureModel(atoms),
        bond_rules=(BondRule("Fe", "O", 1.0, 2.0),),
    )


def test_default_bicolored_bond_becomes_two_half_cylinders():
    styled = apply_styles(
        simple_geometry(),
        StyleConfig(
            atom_size_scale=1.0,
            elements={
                "Fe": AtomStyle(0.6, Color(0.5, 0.1, 0.1)),
                "O": AtomStyle(0.4, Color(1.0, 0.8, 0.0)),
            },
            bonds={"Fe-O": BondStyle(radius=0.08)},
        ),
    )
    cylinders = [
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, CylinderPrimitive)
    ]
    spheres = [
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, SpherePrimitive)
    ]
    assert len(cylinders) == 2
    assert len(spheres) == 2
    assert cylinders[0].end == cylinders[1].start
    # The split makes the portions visible outside the 0.6/0.4 Å spheres equal.
    assert cylinders[0].end == pytest.approx((1.0, 0.0, 0.0))
    assert cylinders[0].material.color != cylinders[1].material.color


def test_single_color_bond_becomes_one_cylinder():
    styled = apply_styles(
        simple_geometry(),
        StyleConfig(
            bonds={
                "Fe-O": BondStyle(
                    radius=0.1,
                    color=Color(0.9, 0.9, 0.9),
                )
            }
        ),
    )
    cylinders = [
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, CylinderPrimitive)
    ]
    assert len(cylinders) == 1



def test_dashed_bond_becomes_requested_visible_segments():
    color = Color(0.7, 0.7, 0.7)
    styled = apply_styles(
        simple_geometry(),
        StyleConfig(
            atom_size_scale=1.0,
            elements={
                "Fe": AtomStyle(0.6, Color(0.5, 0.1, 0.1)),
                "O": AtomStyle(0.4, Color(1.0, 0.8, 0.0)),
            },
            bonds={
                "Fe-O": BondStyle(
                    radius=0.1,
                    color=color,
                    style="dashed",
                    segments=3,
                )
            },
        ),
    )
    cylinders = [
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, CylinderPrimitive)
    ]

    assert len(cylinders) == 3
    assert [item.start[0] for item in cylinders] == pytest.approx(
        (0.6, 0.92, 1.24)
    )
    assert [item.end[0] for item in cylinders] == pytest.approx(
        (0.76, 1.08, 1.4)
    )
    assert all(item.radius == 0.1 for item in cylinders)
    assert all(item.material.color == color for item in cylinders)


def test_dotted_bond_becomes_requested_single_color_spheres():
    color = Color(0.7, 0.7, 0.7)
    styled = apply_styles(
        simple_geometry(),
        StyleConfig(
            atom_size_scale=1.0,
            elements={
                "Fe": AtomStyle(0.6, Color(0.5, 0.1, 0.1)),
                "O": AtomStyle(0.4, Color(1.0, 0.8, 0.0)),
            },
            bonds={
                "Fe-O": BondStyle(
                    radius=0.1,
                    color=color,
                    style="dotted",
                    segments=3,
                )
            },
        ),
    )
    dots = [
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, SpherePrimitive)
        and primitive.material.color == color
    ]

    assert len(dots) == 3
    assert [item.center[0] for item in dots] == pytest.approx((0.7, 1.0, 1.3))
    assert all(item.radius == pytest.approx(0.1) for item in dots)


@pytest.mark.parametrize(
    ("line_style", "primitive_type"),
    (("dashed", CylinderPrimitive), ("dotted", SpherePrimitive)),
)
def test_patterned_bonds_inherit_default_bond_color(
    line_style, primitive_type
):
    color = Color(0.2, 0.4, 0.6)
    styled = apply_styles(
        simple_geometry(),
        StyleConfig(
            default_bond=BondStyle(color=color),
            bonds={"Fe-O": BondStyle(style=line_style, segments=3)},
        ),
    )
    patterned = [
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, primitive_type)
    ]
    if primitive_type is SpherePrimitive:
        patterned = [
            primitive
            for primitive in patterned
            if primitive.material.color == color
        ]

    assert len(patterned) == 3
    assert all(primitive.material.color == color for primitive in patterned)


def test_default_hydrogen_bond_inherits_default_bond_color():
    color = Color(0.2, 0.4, 0.6)
    style = StyleConfig(default_bond=BondStyle(color=color)).bond_style(
        DEFAULT_HYDROGEN_BOND_RULE_ID
    )

    assert style.style == "dashed"
    assert style.color == color


@pytest.mark.parametrize(
    ("kwargs", "exception", "message"),
    (
        ({"style": "custom"}, ValueError, "style"),
        ({"segments": 0}, ValueError, "segments"),
        ({"segments": 2.5}, TypeError, "segments"),
    ),
)
def test_bond_style_validates_segment_configuration(kwargs, exception, message):
    with pytest.raises(exception, match=message):
        BondStyle(**kwargs)

def test_extra_primitives_are_appended_and_written_to_sdl():
    styled = apply_styles(simple_geometry(), StyleConfig())
    extra = CylinderPrimitive(
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 4.0),
        0.03,
        Material(Color(0.0, 0.0, 0.0)),
    )
    scene = make_scene(
        styled.primitives,
        camera=Camera.orthographic(
            direction=(0.0, 20.0, 0.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 0.0, 1.0),
            width=10.0,
        ),
        lights=(PointLight((5.0, -10.0, 10.0)),),
        background=Background(Color(1.0, 1.0, 1.0, alpha=0.0)),
        extra_primitives=(extra,),
    )
    sdl = scene_to_sdl(scene)

    assert scene.primitives[-1] is extra
    assert "orthographic" in sdl
    assert "light_source" in sdl
    assert "background { color rgbt <1, 1, 1, 1> }" in sdl
    assert sdl.count("cylinder {") == 3
    assert sdl.count("sphere {") == 2


def test_depth_shading_fades_primitive_colors_from_an_onset_plane():
    styled = apply_styles(
        simple_geometry(),
        StyleConfig(
            elements={
                "Fe": AtomStyle(0.6, Color(1.0, 0.0, 0.0, alpha=0.4)),
                "O": AtomStyle(0.4, Color(1.0, 0.0, 0.0, alpha=0.4)),
            },
            bonds={
                "Fe-O": BondStyle(
                    radius=0.08,
                    color=Color(1.0, 0.0, 0.0),
                )
            },
            depth_shading=DepthShading(
                origin=(0.8, 0.0, 0.0),
                direction=(1.0, 0.0, 0.0),
                decay_length=1.0,
                target=Color(1.0, 1.0, 1.0),
            ),
            default_finish=Finish(
                ambient=0.1,
                diffuse=0.6,
                phong=0.3,
                specular=0.2,
            ),
        ),
    )
    cylinder = next(
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, CylinderPrimitive)
    )
    spheres = [
        primitive
        for primitive in styled.primitives
        if isinstance(primitive, SpherePrimitive)
    ]

    assert spheres[0].material.color == Color(1.0, 0.0, 0.0, alpha=0.4)
    assert spheres[1].material.color.green == pytest.approx(1.0 - exp(-1.0))
    assert spheres[1].material.color.alpha == 0.4
    factor = exp(-1.0)
    assert spheres[1].material.ambient == pytest.approx(0.1 * factor**2)
    assert spheres[1].material.emission == pytest.approx(1.0 - factor**2)
    assert spheres[1].material.diffuse == pytest.approx(0.6 * factor**2)
    assert spheres[1].material.phong == pytest.approx(0.3 * factor**2)
    assert spheres[1].material.specular == pytest.approx(0.2 * factor**3)
    # A cylinder is shaded at its midpoint (x=0.9 here).
    assert cylinder.material.color.green == pytest.approx(1.0 - exp(-0.1))


def test_depth_shading_converges_to_unlit_target_material():
    shading = DepthShading(
        origin=(0.0, 0.0, 0.0),
        direction=(1.0, 0.0, 0.0),
        decay_length=1.0,
        target=Color(1.0, 1.0, 1.0),
    )

    material = shading.material_at(
        Material(
            Color(0.2, 0.3, 0.4),
            ambient=0.1,
            emission=0.2,
            diffuse=0.6,
            phong=0.3,
            specular=0.2,
        ),
        (100.0, 0.0, 0.0),
    )

    assert material.color == pytest.approx(Color(1.0, 1.0, 1.0))
    assert material.ambient == pytest.approx(0.0)
    assert material.emission == pytest.approx(1.0)
    assert material.diffuse == pytest.approx(0.0)
    assert material.phong == pytest.approx(0.0)
    assert material.specular == pytest.approx(0.0)


def test_depth_shading_can_blend_alpha_toward_target():
    shading = DepthShading(
        origin=(0.0, 0.0, 0.0),
        direction=(1.0, 0.0, 0.0),
        decay_length=1.0,
        target=Color(1.0, 1.0, 1.0, alpha=0.1),
        shade_alpha=True,
    )

    color = shading.color_at(
        Color(0.0, 0.0, 0.0, alpha=0.9),
        (1.0, 0.0, 0.0),
    )

    assert color.alpha == pytest.approx(
        exp(-1.0) * 0.9 + (1.0 - exp(-1.0)) * 0.1
    )


@pytest.mark.parametrize(
    "direction, decay_length, message",
    (
        ((0.0, 0.0, 0.0), 1.0, "direction"),
        ((1.0, 0.0, 0.0), 0.0, "decay_length"),
    ),
)
def test_depth_shading_validates_configuration(
    direction,
    decay_length,
    message,
):
    with pytest.raises(ValueError, match=message):
        DepthShading(
            origin=(0.0, 0.0, 0.0),
            direction=direction,
            decay_length=decay_length,
            target=Color(1.0, 1.0, 1.0),
        )
