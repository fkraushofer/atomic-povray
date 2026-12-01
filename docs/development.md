# Development

## Development install

From a clone of the [repository](https://github.com/fkraushofer/atomic-povray),
install the package in editable mode together with the optional test and
documentation dependencies:

```bash
python -m pip install -e ".[test,docs]"
```

## Running the tests

```bash
python -m pytest
```

The tests cover ordinary and boundary-crossing bonds, skewed cells, clipping
planes, asymmetric and symmetric one-hop extensions, non-recursion, per-plane
extension control, replication identities, bicolored styling, extra
primitives, shared and overridden finishes, gamma settings, and SDL output.
POV-Ray itself is only needed for tests that actually render; SDL and INI
generation tests run without it.

## Building the documentation

The documentation uses [Sphinx](https://www.sphinx-doc.org/) with
[MyST Markdown](https://myst-parser.readthedocs.io/) pages in `docs/` and API
reference pages generated from docstrings. Build it locally with:

```bash
python -m sphinx -W --keep-going -b html docs docs/_build/html
```

then open `docs/_build/html/index.html`. The `-W` flag turns warnings into
errors, matching the Read the Docs build.

When adding a public name to `atomic_povray.__all__`, also add it to the
matching page under `docs/api/`. When a public API or documented workflow
changes, update the relevant guide page, the README, and any affected example
or notebook.
