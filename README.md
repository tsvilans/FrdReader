# FrdReader
A library for reading both binary and ASCII `.frd` results files from CalculiX.
Includes .NET/CLI and Python wrappers.

![Results of a laminated beam.](img/frd_reader_01.png)

## Install pyfrd

Clone the repository and activate the Conda environment or virtual environment
where you want to use `pyfrd`. For example, run `conda activate ctanalysis`.

From the repository root, build and install `pyfrd` with NumPy and VTK.

```text
python -m pip install ./pyfrd
```

With uv, use `uv pip install ./pyfrd`. For a reader-only install in a fresh
environment, add `--no-deps` to skip NumPy and VTK.

Building from source requires CMake and a C++ toolchain. Use GCC or Clang on
Linux, Xcode Command Line Tools on macOS, or Visual Studio Build Tools with
C++ support on Windows. Use Python 3.9 or later.

### Install a built wheel

If you want to build a wheel for later installation, run:

```text
python -m pip wheel --no-deps --wheel-dir build/wheels ./pyfrd
```

In the target environment, install the wheel using its actual filename.

```text
python -m pip install "build/wheels/YOUR_WHEEL.whl"
```

Use the same wheel path with `uv pip install` if you prefer uv. If you rebuild a
wheel at the same version and its dependencies are already installed, add
`--force-reinstall --no-deps` to the pip command to replace just `pyfrd`.

Verify the import from any directory.

```text
python -c "import pyfrd; print(pyfrd.__file__)"
```

### Native library and .NET assembly

Build `libfrd` from the repository root with CMake and pybind11 available.

```text
cmake -S . -B build
cmake --build build --config Release
```

For the .NET assembly, build the project in the `FrdReader` subdirectory.

## Dynamic results

`FrdReader` reads the extra `1P` parameter records preceding modal result blocks
in both ASCII and binary CalculiX FRD files. Results remain indexed by result
step, field, component, and node, so successive eigenmodes do not overwrite each
other:

```python
from pyfrd import FrdReader

reader = FrdReader()
reader.read("results.frd")
for step, fields in reader.values.items():
    header = reader.metadata[step]["DISP"]
    if header.mode > 0:
        print(header.mode, header.value)  # Mode number and frequency in Hz
        displacement_x = fields["DISP"]["D1"]
```

`metadata[step][field]` exposes `mode`, `analysis`, and `value` in addition to
the existing header properties. For static results, `mode` is zero and `value`
is the result time. Mode numbers and result step numbers can differ. Frequencies
are stored as written by CalculiX, without application-specific corrections.
Rebuild the Python extension to use this API; a previously installed binary
will not include it.

After building/installing `pyfrd`, run the standalone regression tests:

```bash
python -m unittest discover -s tests -v
```

These tests cover static and multiple modal datasets, ASCII and binary input,
mode frequencies, displacement-only results, sparse node IDs, and reader reuse.

## Export to VTK for ParaView

After installation, run the exporter from any directory.

```bash
python -m pyfrd.frd_to_vtk results.frd vtk_out
```

Open `vtk_out/results.pvd` in ParaView. It collects one `.vtu` file per FRD
result step, including static results and eigenmodes. The slider follows FRD
result-step IDs. Modal files carry the mode number and frequency as field data.
The accompanying `results_datasets.json` lists the exported arrays and source metadata.

Use `--step` to select result steps, `--raw-sdvs` to retain the original state
variables, or `--sdv-field` to group UMAT state variables into named scalar,
vector, or tensor arrays. The SDV indices and component order come from your UMAT.

```bash
python -m pyfrd.frd_to_vtk results.frd vtk_out \
    --sdv-field density SDV13 \
    --sdv-field material_axis SDV14:SDV16
python -m pyfrd.frd_to_vtk --help
```

After installation, you can import `pyfrd` from any directory and export
results from an existing `FrdReader` instance.

```python
import pyfrd

pvd_path = pyfrd.frd_to_vtk.export(reader, "vtk_out", "results")
```

NumPy and VTK load when you access `pyfrd.frd_to_vtk`.
