# Design overview

This page summarizes the architecture behind the public API. It is useful when
writing plugins or contributing to the package.

## Staged pipeline

```text
ASE structure ──▶ geometry ──▶ styled primitives ──▶ scene ──▶ POV-Ray SDL/INI ──▶ image
 load_structure   build_geometry   apply_styles        make_scene   write_scene /     render_scene
                                                                    write_ini
```

1. **Input.** Any ASE-readable file is loaded into a
   {class}`~atomic_povray.StructureModel`, which wraps an {class}`ase.Atoms`
   object by composition rather than inheritance.
2. **Geometry.** {func}`~atomic_povray.build_geometry` produces an immutable
   {class}`~atomic_povray.GeometryModel`: displayed atom instances, bonds,
   complete periodic environments, and coordination polyhedra. All expensive
   structural work (periodic neighbor searches, coordination analysis, hull
   construction) happens here and only here.
3. **Styling.** {func}`~atomic_povray.apply_styles` resolves geometry into
   generic primitives (spheres, cylinders, triangle meshes, and text) using a
   rule-based resolver. Structural objects carry no colors, finishes, or
   renderer methods.
4. **Scene.** {func}`~atomic_povray.make_scene` combines primitives,
   `extra_primitives`, camera, lights, background, and fog.
5. **Backend.** The POV-Ray backend serializes primitives to SDL and render
   settings to INI. It performs no chemical analysis.

Camera, lighting, background, image size, and render-quality changes never
rebuild geometry. Style changes never repeat bond discovery.

## Geometry invariants

- {class}`~atomic_povray.DisplayBounds` is the sole boundary model. Its three
  half-open fractional ranges combine replication, offset, and cropping;
  optional Cartesian cutoff planes use a normal and a signed distance from the
  origin.
- Fractional faces and cutoff planes follow the same clipping and extension
  rules, and each can independently disable bond extensions.
- Bond rules are directional at boundaries: `BondRule("Fe", "O", ...)` lets an
  in-bounds Fe pull in an outside O, not the reverse, unless
  `extension_mode="symmetric"` is requested.
- Extension atoms are strictly one hop deep: they may terminate bonds but never
  start another search.
- Atom identity is stable as {class}`~atomic_povray.AtomKey`
  `(source_index, image_shift)`.

## Styling precedence

Atom appearance resolves through global defaults, element style,
coordination rules, selection rules, and finally individual-atom overrides
(source atom, then displayed instance). The effective atom size scale is
applied only after all radii are resolved. Bond appearance comes from the
style associated with each bond rule; solid, dashed, and dotted bonds all
produce ordinary primitives. Depth shading is applied during style resolution,
not in geometry or lighting.

## Extension point

`extra_primitives` is the supported way to add externally generated content
such as unit-cell edges, arrows, labels, or isosurfaces. Domain-specific
calculations belong in plugins that produce generic primitives; see
{doc}`guide/plugins`.
