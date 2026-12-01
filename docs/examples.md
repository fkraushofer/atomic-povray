# Examples

The repository contains executable example scripts in {repo}`examples/` and
Jupyter notebooks in {repo}`notebooks/`.

| Start here if you want to… | Example |
| --- | --- |
| Work interactively in Jupyter | {repo}`Minimal notebook <notebooks/prototype_workflow.ipynb>` |
| Start from a standalone script | {repo}`Minimal script <examples/minimal_workflow.py>` |
| Render any ASE-readable file | {repo}`Single-file renderer <examples/render_file.py>` |
| Render several files consistently | {repo}`Batch renderer <examples/render_batch.py>` |
| Build a detailed surface-science figure | {repo}`Hematite side view <examples/hematite_side_view.py>` |
| Configure project settings and specific atom-style overrides | {repo}`Rh/H₂O on hematite <examples/rh_h2o_hematite.py>` with its {repo}`reusable profile <examples/hematite_profile.py>` |
| Adapt a complete interactive workflow | {repo}`Hematite notebook <notebooks/hematite_side_view.ipynb>` |

## Running the scripts

Run the executable examples as modules from the repository root:

```bash
python -m examples.minimal_workflow
python -m examples.hematite_side_view
python -m examples.rh_h2o_hematite
python -m examples.render_file POSCAR
python -m examples.render_batch "*.vasp"
python -m examples.render_file POSCAR --quality 3
python -m examples.render_batch "*.vasp" --quality 3
```

Because `-m` takes a module name, use `python -m examples.render_file`, not
`python -m examples.render_file.py`.

Render quality defaults to `5` throughout the package and examples. For quick
camera and styling previews, pass `--quality 3` to the single-file or batch
renderer; the same value can be passed as `quality=3` when calling their
Python functions.

## Minimal script

The minimal script deliberately has no argument parser. It resolves POV-Ray
from the `POVRAY` environment variable or searches for `povray` on `PATH`; if
neither succeeds, it skips rendering and prints how to configure the path.
Commented Windows and Linux path examples near the top of the script can also
be adapted directly.

## Single-file and batch renderers

`examples/render_file.py` uses default unit-cell bounds (all fractional ranges
0–1), default ball-and-stick styling, an orthographic camera targeted at the
average atomic position, and automatic framing from the projected atom
coordinates. Select Cartesian or lattice-vector directions with
`--view x|y|z|a|b|c` and `--up`; signed directions such as `--view -x` are also
accepted.

The batch script accepts both shell-expanded file lists and quoted wildcard
patterns, skips matches that ASE cannot read with a warning, and writes each
PNG beside its input unless `--output-dir` is supplied. Each skip warning
includes the file name and ASE's original exception.

These two general scripts are intended as starting points: copy both into a
working directory outside the repository and adapt their shared settings
there.

## Hematite examples

The side-view and Rh/H₂O examples render by default. Pass `--no-render` to
write only the POV-Ray scene, `--povray PATH` to select the executable, or
`--output PATH` to choose the image location. Without `--povray`, they check
the `POVRAY` environment variable and then search for `povray` on `PATH`.
Inputs are located relative to the repository, while generated files default
to the shell's current working directory.

The Rh/H₂O example intentionally keeps reusable choices separate from scene
construction. Copy `hematite_profile.py` into a project's own `render` package
and adapt it there; an installed atomic-povray package never needs to be
edited. See {doc}`guide/profiles`.
