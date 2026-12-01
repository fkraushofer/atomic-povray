"""Sphinx configuration for the atomic-povray documentation."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Document the checked-out sources even when an older copy is installed.
sys.path.insert(0, str(ROOT / "src"))

# Read the version without tomllib, which needs Python 3.11.
_pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
_version_match = re.search(r'^version\s*=\s*"([^"]+)"', _pyproject, re.M)

project = "atomic-povray"
author = "Florian Kraushofer"
copyright = "the atomic-povray authors"
release = _version_match.group(1) if _version_match else "unknown"
version = ".".join(release.split(".")[:2])

extensions = [
    "myst_parser",
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.intersphinx",
    "sphinx.ext.extlinks",
    "sphinx.ext.viewcode",
    "sphinx_copybutton",
]

source_suffix = {".md": "markdown", ".rst": "restructuredtext"}
exclude_patterns = ["_build"]

# -- MyST --------------------------------------------------------------------
myst_enable_extensions = ["colon_fence", "deflist"]
myst_heading_anchors = 4

# -- autodoc -----------------------------------------------------------------
autodoc_member_order = "bysource"
autodoc_typehints = "description"
autodoc_typehints_format = "short"
autodoc_preserve_defaults = True
autodoc_default_options = {
    "members": True,
    "show-inheritance": False,
}
# Interactive widgets are optional; never require them to build the docs.
autodoc_mock_imports = ["ipywidgets", "IPython"]
napoleon_google_docstring = False
napoleon_numpy_docstring = True

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "numpy": ("https://numpy.org/doc/stable", None),
    "ase": ("https://ase.gitlab.io/ase", None),
}

# Links to files in the repository (examples, notebooks, plugins).
_REPO = "https://github.com/fkraushofer/atomic-povray"
extlinks = {
    "repo": (f"{_REPO}/blob/main/%s", "%s"),
}

# -- HTML --------------------------------------------------------------------
html_theme = "furo"
html_title = f"atomic-povray {release}"
html_theme_options = {
    "source_repository": _REPO,
    "source_branch": "main",
    "source_directory": "docs/",
}
copybutton_prompt_text = r">>> |\.\.\. |\$ "
copybutton_prompt_is_regexp = True
