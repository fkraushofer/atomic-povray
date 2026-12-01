# Installation

atomic-povray requires Python 3.10 or newer, together with
[ASE](https://ase.gitlab.io/ase/), NumPy, and SciPy. Rendering images additionally
requires a [POV-Ray](https://www.povray.org/) executable; writing `.pov` and
`.ini` files does not.

## Create a Conda environment

The recommended setup uses Conda to keep atomic-povray and its dependencies
separate from other Python software. If Conda is not installed yet, follow the
[official Conda installation instructions](https://docs.conda.io/docs/user-guide/install/download.html).
The [Conda environment guide](https://docs.conda.io/docs/user-guide/tasks/manage-environments.html)
provides more background on creating and activating environments.

Open a terminal (or the Anaconda Prompt on Windows) and create a new
environment:

```bash
conda create -n atomic-povray python=3.12 povray -c conda-forge
conda activate atomic-povray
```

The `povray` Conda package puts the renderer executable on the active
environment's `PATH`. A separate system installation works equally well.

## Install the package

Download the [repository](https://github.com/fkraushofer/atomic-povray) and
extract it if necessary. Then change into the package directory, which is the
folder that contains `pyproject.toml`, and install from there:

```bash
cd path/to/atomic-povray
python -m pip install .
```

The final dot means "install the package in the current directory", so the
command fails if it is run from another folder. The standard installation
includes everything needed to use atomic-povray; it does not install the test
suite or JupyterLab.

Optional extras add support for specific workflows:

| Extra | Command | Adds |
| --- | --- | --- |
| `notebook` | `python -m pip install ".[notebook]"` | JupyterLab and ipywidgets for the notebooks and {doc}`interactive rendering <guide/interactive>` |
| `test` | `python -m pip install ".[test]"` | pytest, for running the test suite |
| `docs` | `python -m pip install ".[docs]"` | Sphinx and the theme used to build this documentation |

(configure-the-pov-ray-executable)=
## Configure the POV-Ray executable

Pass the command or full executable path to
{attr}`RenderConfig.executable <atomic_povray.RenderConfig.executable>`. On
Linux, and with the Conda package on any platform, the executable is normally:

```python
config = RenderConfig(executable="povray")
```

A typical standalone Windows installation uses one of these paths:

```python
config = RenderConfig(
    executable=r"C:\Program Files\POV-Ray\v3.7\bin\pvengine64.exe"
)
# POV-Ray 3.8 commonly installs under:
# r"C:\Program Files\POV-Ray\v3.8\bin\pvengine64.exe"
```

The exact version directory depends on the installed release. The package
detects `pvengine*.exe` and calls it with `/NR /RENDER ... /EXIT` (`/NR` stops
POV-Ray for Windows from reopening editor files from its previous session);
other executables are called with the generated INI filename.

The examples also accept a `POVRAY` environment variable, which keeps
machine-specific paths out of scripts and notebooks:

```python
import os

config = RenderConfig(executable=os.environ.get("POVRAY", "povray"))
```

To store the executable path persistently in the active Conda environment, run:

```bash
conda env config vars set POVRAY=/path/to/povray
conda deactivate
conda activate atomic-povray
```

On Windows, quote the complete assignment when the path contains spaces:

```bat
conda env config vars set "POVRAY=C:\Program Files\POV-Ray\v3.8\bin\pvengine64.exe"
conda deactivate
conda activate atomic-povray
```

Reactivating the environment makes the new variable available to Python and
the example scripts. Use `conda env config vars unset POVRAY` to remove it
again.
