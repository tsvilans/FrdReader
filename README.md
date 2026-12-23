# FrdReader
A library for reading both binary and ASCII `.frd` results files from CalculiX.
Includes .NET/CLI and Python wrappers.

![Results of a laminated beam.](img/frd_reader_01.png)

## Installation

- Clone the repository.

For `libfrd`, in the repository directory:
```
mkdir build
cd build
cmake ..
cmake --build . --config Release
```

For the `FrdReader` .NET assembly:
- Build the project in the `FrdReader` subdirectory.

For `pyfrd`:
- In the `pyfrd` subdirectory, run `pip install .`

This will build and install `pyfrd` and its dependencies using the `scikit-build-core` build system.

## Dependencies
- CMake v3.15 or higher

Additionally, for `pyfrd`:
- Python
- sci-kit-build (`pip install scikit-build`)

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

From the repository root, install the exporter dependencies with Python 3.9 or later.

```bash
python -m pip install './pyfrd[vtk]'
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
