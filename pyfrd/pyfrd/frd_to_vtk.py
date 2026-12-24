r"""Convert nodal results from a CalculiX FRD file to VTK for ParaView.

Usage
-----
python -m pyfrd.frd_to_vtk FRD OUTPUT_DIRECTORY [options]

Run in an environment with numpy, vtk, and a pyfrd build that reads your FRD.
FRD is the input file. OUTPUT_DIRECTORY is created if needed. Open the .pvd
collection in ParaView. It references one .vtu per selected result step.
The *_datasets.json index records the source fields, exported arrays,
available result metadata, and any composite calculation parameters.

General options
---------------
--step ID
    Integer FRD result-step ID, repeatable. Default: export all. This ID can
    differ from the CalculiX *STEP number, physical time, or mode number.
--workers N
    Positive number of frames that can be exported concurrently. Default: 1.
    Increasing this number can increase peak memory consumption.
--compression {lz4,zlib,none}
    Compression for the binary VTU files. Default: lz4.
--get-invariants-from FIELD [FIELD ...]
    Calculate scalar invariants and principal values only for the named
    tensors, for example --get-invariants-from stress_local TOSTRAIN.
    Repeat the option if convenient. Tensor names are case-sensitive. By
    default, no scalar invariants or principal values are written.
    The principal direction vectors of standard STRESS and TOSTRAIN are
    still written whenever those real symmetric tensors are available.
    Use GLOBAL=YES for those fields in CalculiX. The exporter uses their
    XYZ components directly and does not rotate tensors or vectors.
--raw-sdvs
    Include all original SDV scalars for debugging, including those used
    in named mappings. By default, only named SDV mappings are exported.
--strain-shear {tensor,engineering}
    Shear convention for recognized FRD strain fields. Default: tensor.
    Choose engineering to divide gamma_ij by two when building the tensor.
    Set the convention for custom SDV strain tensors in KIND below.
-h, --help
    Show help and exit.

Optional SDV mappings
---------------------
Use positive integers or labels such as SDV14. A range is inclusive and
ascending. For example, 1:6, SDV1:SDV6, and SDV1 to SDV6 all expand to
the six components SDV1 through SDV6. List components individually to
specify a different order. Indices and component order come from the UMAT.

--sdv-field NAME [KIND] COMPONENT [COMPONENT ...]
    Construct a named field. With KIND omitted, the expanded component
    count selects the shape:

        1  Scalar, for example --sdv-field rho SDV13
        3  Vector in XYZ order, for example --sdv-field dir_longit 14:16
        6  Symmetric tensor in XX, YY, ZZ, XY, XZ, YZ order
        9  Full tensor in XX, XY, XZ, YX, YY, YZ, ZX, ZY, ZZ order

    KIND, when present, is stress, strain, or strain-engineering and
    requires six components. strain-engineering halves the three shear
    entries. Use KIND=stress (written as the token stress) for a mapped
    tensor selected by --failure-stress or to get von Mises stress.
    Use a strain kind to get equivalent deviatoric strain. An untyped
    symmetric tensor can still be selected for general scalar invariants.
    Repeat --sdv-field to define multiple arrays.
--axes-from-sdv
    Beam preset. Group SDV1–3, SDV4–6, and SDV7–9 into UMAT_axis_1,
    UMAT_axis_2, and UMAT_axis_3. Use this preset or --sdv-axis.
--sdv-axis NAME COMPONENT [COMPONENT ...]
    Alias for a three-component SDV vector. Recorded values are copied
    without normalization. Repeat for additional axes.
--sdv-tensor NAME [KIND] COMPONENT [COMPONENT ...]
    Alias for a six- or nine-component SDV tensor. Repeat as needed.

Choose unique output names for SDV mappings. Frames without SDVs skip
these mappings. A frame with SDVs but missing a requested index raises an
error, as does a selection containing no SDV fields.

Material-frame composite diagnostics
------------------------------------
--failure-stress FIELD
    Select a tensor whose components are already in the material frame.
    Axis 1 is along the fibre; for wood, use longitudinal, radial, and
    tangential axes as directions 1, 2, and 3.

    For GLOBAL=YES or the default global output for solids, use the name
    of a tensor mapped from local UMAT stress SDVs with --sdv-field or --sdv-tensor.
    For GLOBAL=NO, use STRESS only when its output axes match the material
    axes. GLOBAL=NO uses the orientation known to CalculiX. An internal
    UMAT orientation does not by itself define that output orientation.
    The exporter assumes the selected tensor is local and uses it directly.

--tsai-wu-strengths T1 C1 T2 C2 T3 C3 S12 S13 S23
    Enable the 3D quadratic Tsai–Wu index. Enter nine positive strength
    magnitudes in the same units as the selected stress. Ti and Ci are
    uniaxial tensile and compressive strengths along material axis i.
    Sij is the shear strength in the ij plane. Compression stress is
    negative; compressive strengths Ci are positive magnitudes.

--tsai-wu-interactions F12_STAR F13_STAR F23_STAR
    Required when strengths are given. These are dimensionless normalized
    interaction coefficients, f_ij = F_ij / sqrt(F_ii*F_jj), with
    F_ii = 1/(Ti*Ci). The three values must give a positive semidefinite
    normal quadratic form. Enter 0 0 0 only if you intend to assume zero
    interaction. The linear coefficient is 1/Ti - 1/Ci. The quadratic
    terms include normal stress interactions and (tau_ij/Sij)**2.

The script skips identified modal frames and known real/imaginary stress
pairs when computing failure results. If analysis metadata is unavailable,
select only physically loaded result steps. Results are screening measures
on the nodal tensors exposed by pyfrd, which may be extrapolated or
averaged. Local tensors averaged across changing material frames and
nodally averaged failure indices can differ from integration-point
evaluation. Apply strengths and interactions appropriate to the material,
grade, and material state. The transverse normal magnitude has stress
units and no failure threshold of its own.

Output arrays
-------------
Point data
    FRD_node_id identifies the original node. DISP and other recognized
    vectors have three components (X, Y, Z). DISP_D1 through DISP_D3 are
    replaced by the corresponding DISP components. A recognized tensor
    has nine components in VTK row-major order:
    XX, XY, XZ, YX, YY, YZ, ZX, ZY, ZZ.
    Other ungrouped source components are exported as scalars. Original
    SDV scalars are written when --raw-sdvs is set.
    Missing nodal values are NaN.

Cell and field data
    Cell arrays FRD_element_id, FRD_group, and FRD_material_id contain the
    original FRD identifiers. Field data includes FRD_result_step, which is
    also the PVD slider coordinate. When available, mode_number and
    frequency_hz describe modal frames, and FRD_result_value holds the
    nonmodal numeric header value. Frequency is in Hz if the model's time
    unit is seconds.

Derived tensor data
    FIELD is the exported tensor name. Scalar quantities below are written
    only for names selected via --get-invariants-from. Let p1 >= p2 >= p3
    be the tensor's principal
    values, D = T - tr(T)*I/3 its deviator, and D:D the squared Frobenius
    norm of D. The following are scalar arrays unless stated otherwise.

    FIELD_I1 = tr(T), FIELD_mean_normal = I1/3.
        Same units as T. With tension positive, pressure is -mean_normal.
    FIELD_I2 = p1*p2 + p1*p3 + p2*p3.
        Second invariant of the full tensor, in squared tensor units.
    FIELD_I3 = p1*p2*p3 = det(T).
        Third invariant of the full tensor, in cubed tensor units.
    FIELD_J2 = (D:D)/2; FIELD_J3 = det(D).
        Second and signed third deviatoric invariants, in squared and
        cubed tensor units respectively. For strain they are dimensionless.
    FIELD_lode_angle_deg.
        acos((3*sqrt(3)/2)*J3/J2**1.5)/3, expressed in degrees. The
        convention is 0 for axisymmetric tension, 30 for pure shear,
        and 60 for axisymmetric compression. It is NaN when J2 is zero.
    FIELD_von_mises = sqrt(3*J2) for stress, in stress units.
    FIELD_equivalent_deviatoric = sqrt(4*J2/3) for strain, dimensionless.
        This is a measure of the exported strain tensor.
    FIELD_principal_max, FIELD_principal_mid, FIELD_principal_min.
        Principal values in descending algebraic order, in tensor units.
    FIELD_principal_dir_max, FIELD_principal_dir_mid, FIELD_principal_dir_min.
        Always written for standard real symmetric STRESS and TOSTRAIN
        when present. Use GLOBAL=YES so the three vector components are in
        global XYZ for ParaView. Local SDV tensors have no direction-vector
        output. Vector sign is arbitrary. Repeated eigenspaces give NaN
        for the directions that are nonunique.

Composite output
    FIELD is the source selected with --failure-stress.
    FIELD_transverse_normal_stress_magnitude = hypot(S22, S33).
        Magnitude of the two transverse normal stresses in the chosen
        radial and tangential axes, in stress units. This omits S23 and
        discards the signs of S22 and S33.
    FIELD_transverse_principal_max and FIELD_transverse_principal_min.
        Signed in-plane principal stresses from the 2–3 block, including
        S23. Both are scalar fields in stress units.
    FIELD_tsai_wu_index.
        Dimensionless. One is the fitted failure surface; values at or
        above one reach or exceed it. This is the polynomial index.

Examples
--------
Export all frames:
    python -m pyfrd.frd_to_vtk beam.frd vtk_out

Use standard stress already written in material coordinates:
    python -m pyfrd.frd_to_vtk beam.frd vtk_out --failure-stress STRESS

Use local stress in SDV1–6, density in SDV13, and material axes in SDV14–19:
    python -m pyfrd.frd_to_vtk beam.frd vtk_out --workers 4 \
        --sdv-field stress_local stress SDV1:SDV6 \
        --sdv-field rho SDV13 \
        --sdv-field dir_longit SDV14:SDV16 --sdv-field dir_radial SDV17:SDV19 \
        --get-invariants-from stress_local --failure-stress stress_local

To enable Tsai-Wu, add the following using your calibrated values:
    --tsai-wu-strengths T1 C1 T2 C2 T3 C3 S12 S13 S23 \
    --tsai-wu-interactions F12_STAR F13_STAR F23_STAR
"""

import argparse
import json
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from pyfrd import FrdReader
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.vtkCommonCore import vtkIdTypeArray, vtkPoints
from vtkmodules.vtkCommonDataModel import (
    VTK_HEXAHEDRON,
    VTK_LINE,
    VTK_QUAD,
    VTK_QUADRATIC_EDGE,
    VTK_QUADRATIC_HEXAHEDRON,
    VTK_QUADRATIC_QUAD,
    VTK_QUADRATIC_TETRA,
    VTK_QUADRATIC_TRIANGLE,
    VTK_QUADRATIC_WEDGE,
    VTK_TETRA,
    VTK_TRIANGLE,
    VTK_WEDGE,
    vtkCellArray,
    vtkUnstructuredGrid,
)
from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridWriter

# FRD connectivity as exposed by FrdReader, converted to VTK connectivity.
CELL_TYPES = {
    1: (VTK_HEXAHEDRON, 8, None),
    2: (VTK_WEDGE, 6, None),
    3: (VTK_TETRA, 4, None),
    4: (VTK_QUADRATIC_HEXAHEDRON, 20, (*range(12), *range(16, 20), *range(12, 16))),
    5: (VTK_QUADRATIC_WEDGE, 15, (*range(9), *range(12, 15), *range(9, 12))),
    6: (VTK_QUADRATIC_TETRA, 10, None),
    7: (VTK_TRIANGLE, 3, None),
    8: (VTK_QUADRATIC_TRIANGLE, 6, None),
    9: (VTK_QUAD, 4, None),
    10: (VTK_QUADRATIC_QUAD, 8, None),
    11: (VTK_LINE, 2, None),
    12: (VTK_QUADRATIC_EDGE, 3, (0, 2, 1)),
}
VECTOR_FIELDS = {
    "DISP", "DISPI", "DISPII", "VELO", "VELOCITY", "ACC", "ACCE", "ACCEL",
    "FORC", "FORCE", "RF", "FLUX", "HFL", "CURR", "EMFB", "EMFE", "CFLUX", "V3DF",
}
STRESS_FIELDS = {"STRESS", "STRESSI", "STRESSII", "S"}
STRAIN_FIELDS = {"TOSTRAIN", "TOSTRAII", "STRAIN", "STRAINII", "MESTRAIN", "MESTRAII", "E", "ME"}
COMPLEX_FIELDS = {
    "STRESS": ("STRESSI", "STRESSII"),
    "TOSTRAIN": ("TOSTRAII",),
    "STRAIN": ("STRAINII",),
    "MESTRAIN": ("MESTRAII",),
}
IMAGINARY_FIELDS = {part for parts in COMPLEX_FIELDS.values() for part in parts}
TENSOR_LABELS = ("XX", "XY", "XZ", "YX", "YY", "YZ", "ZX", "ZY", "ZZ")
TENSOR_SUFFIX = {
    "XX": "XX", "YY": "YY", "ZZ": "ZZ", "XY": "XY", "YX": "XY",
    "XZ": "XZ", "ZX": "XZ", "YZ": "YZ", "ZY": "YZ",
}
SYMMETRIC_LABELS = ("XX", "YY", "ZZ", "XY", "XZ", "YZ")
SYMMETRIC_TO_VTK = [0, 3, 4, 3, 1, 5, 4, 5, 2]
ID_DTYPE = np.int64 if vtkIdTypeArray().GetDataTypeSize() == 8 else np.int32


def build_mesh(nodes, elements):
    node_ids = np.array(sorted(nodes), dtype=np.int64)
    node_index = {int(node): index for index, node in enumerate(node_ids)}
    points = np.array([(nodes[n].x, nodes[n].y, nodes[n].z) for n in node_index])
    element_ids = np.array(sorted(elements), dtype=np.int64)
    offsets = np.empty(len(element_ids) + 1, dtype=ID_DTYPE)
    offsets[0] = 0
    connectivity = np.empty(20 * len(element_ids), dtype=ID_DTYPE)
    types = np.empty(len(element_ids), dtype=np.uint8)
    groups = np.empty(len(element_ids), dtype=np.int64)
    materials = np.empty(len(element_ids), dtype=np.int64)
    position = 0
    for i, element_id in enumerate(element_ids):
        element = elements[int(element_id)]
        try:
            vtk_type, count, order = CELL_TYPES[element.type]
        except KeyError:
            raise ValueError(f"Unsupported FRD cell type {element.type} on element {element_id}") from None
        indices = element.indices
        if len(indices) != count:
            raise ValueError(f"Element {element_id} has {len(indices)} nodes; expected {count}")
        if order is not None:
            indices = [indices[j] for j in order]
        connectivity[position:position + count] = [node_index[node] for node in indices]
        position += count
        offsets[i + 1] = position
        types[i] = vtk_type
        groups[i] = element.group
        materials[i] = element.material
    connectivity.resize(position, refcheck=False)
    return (points, offsets, connectivity, types, {
        "FRD_element_id": element_ids,
        "FRD_group": groups,
        "FRD_material_id": materials,
    }), node_ids, node_index


def component_array(values, node_index):
    """Align values by FRD node ID, preserving missing values as NaN."""
    index = np.fromiter((node_index[n] for n in values), dtype=np.intp, count=len(values))
    data = np.empty(len(node_index), dtype=np.float64)
    if len(values) != len(data):
        data.fill(np.nan)
    data[index] = np.fromiter(values.values(), dtype=np.float64, count=len(values))
    return data


def complete_group(components, labels, suffix_pattern, aliases=None):
    """Find one unambiguous set of components with a common prefix."""
    groups = {}
    for key in components:
        match = re.fullmatch(suffix_pattern, key.upper())
        if match:
            prefix, suffix = match.groups()
            label = aliases[suffix] if aliases else suffix
            group = groups.setdefault(prefix.rstrip("_"), {})
            group[label] = key if label not in group else None
    candidates = [
        [group[label] for label in labels]
        for group in groups.values()
        if all(group.get(label) is not None for label in labels)
    ]
    return candidates[0] if len(candidates) == 1 else None


def tensor_components(components, recognized):
    # XYZ suffixes unambiguously identify a tensor. Numeric suffixes are only
    # interpreted for known tensors, so generic SDVs keep their own meanings.
    suffixes = "|".join(TENSOR_SUFFIX)
    full = complete_group(components, TENSOR_LABELS, rf"(.*?)_?({'|'.join(TENSOR_LABELS)})")
    if full:
        return full, False
    symmetric = complete_group(
        components, SYMMETRIC_LABELS, rf"(.*?)_?({suffixes})", TENSOR_SUFFIX
    )
    if symmetric:
        return symmetric, True
    if recognized:
        numeric = {"11": "XX", "22": "YY", "33": "ZZ", "12": "XY", "21": "XY",
                   "13": "XZ", "31": "XZ", "23": "YZ", "32": "YZ"}
        return complete_group(
            components, SYMMETRIC_LABELS, rf"(.*?)_?({'|'.join(numeric)})", numeric
        ), True
    return None, False


def vector_components(field, components):
    keys = complete_group(components, "XYZ", r"(.*?)([XYZ])")
    if keys:
        return keys
    if field in VECTOR_FIELDS:
        return complete_group(components, "123", r"(.*?)([123])")
    return None


def principal_results(tensor, kind, *, invariants=True, directions=True):
    """Compute real symmetric tensor invariants and principal directions."""
    count = len(tensor)
    if invariants:
        principal = np.full((count, 3), np.nan)
        trace = np.full(count, np.nan)
        second = np.full(count, np.nan)
        third = np.full(count, np.nan)
        j2 = np.full(count, np.nan)
        j3 = np.full(count, np.nan)
        lode = np.full(count, np.nan)
    if directions:
        principal_vectors = np.full((count, 3, 3), np.nan)

    for start in range(0, count, 32768):
        end = min(start + 32768, count)
        block = tensor[start:end]
        finite = np.isfinite(block).all(axis=(1, 2))
        if not finite.any():
            continue
        indices = np.flatnonzero(finite) + start
        matrices = block[finite]
        if directions:
            eigenvalues, eigenvectors = np.linalg.eigh(matrices)
            eigenvectors = eigenvectors[:, :, ::-1].copy()
        else:
            eigenvalues = np.linalg.eigvalsh(matrices)
        eigenvalues = eigenvalues[:, ::-1]

        if invariants:
            trace[indices] = eigenvalues.sum(axis=1)
            principal[indices] = eigenvalues

            hi, mid, lo = eigenvalues.T
            second[indices] = hi * mid + hi * lo + mid * lo
            third[indices] = hi * mid * lo

            # Subtract a common reference before centering to avoid a spurious
            # deviator from rounding the mean of three identical eigenvalues.
            shifted = eigenvalues - eigenvalues[:, 1:2]
            deviator = shifted - shifted.mean(axis=1, keepdims=True)
            j2[indices] = 0.5 * np.einsum("ni,ni->n", deviator, deviator)
            j3[indices] = np.prod(deviator, axis=1)
            # Normalize before evaluating J3/J2**1.5 to avoid unit-dependent cutoffs.
            size = np.max(np.abs(deviator), axis=1)
            nonzero = size > 0
            unit = deviator[nonzero] / size[nonzero, None]
            unit_j2 = 0.5 * np.einsum("ni,ni->n", unit, unit)
            arg = (1.5 * np.sqrt(3.0)) * np.prod(unit, axis=1) / unit_j2**1.5
            lode[indices[nonzero]] = np.degrees(np.arccos(np.clip(arg, -1.0, 1.0))) / 3.0

        if directions:
            # A principal direction is an axis (v and -v are equivalent). Choose a
            # reproducible sign and mark directions in repeated eigenspaces as NaN.
            row = np.arange(len(indices))[:, None]
            pivot = np.argmax(np.abs(eigenvectors), axis=1)
            signs = np.sign(eigenvectors[row, pivot, np.arange(3)])
            eigenvectors *= signs[:, None, :]
            tolerance = 1e-8 * np.max(np.abs(eigenvalues), axis=1)
            close = (eigenvalues[:, :-1] - eigenvalues[:, 1:]) <= tolerance[:, None]
            undefined = np.column_stack((close[:, 0], close.any(axis=1), close[:, 1]))
            eigenvectors = np.where(undefined[:, None, :], np.nan, eigenvectors)
            principal_vectors[indices] = eigenvectors

    result = {}
    if invariants:
        result.update(I1=trace, I2=second, I3=third, mean_normal=trace / 3.0,
                      J2=j2, J3=j3, lode_angle_deg=lode)
        if kind == "stress":
            result["von_mises"] = np.sqrt(3.0 * j2)
        elif kind == "strain":
            result["equivalent_deviatoric"] = np.sqrt((4.0 / 3.0) * j2)
    for i, rank in enumerate(("max", "mid", "min")):
        if invariants:
            result[f"principal_{rank}"] = principal[:, i]
        if directions:
            result[f"principal_dir_{rank}"] = principal_vectors[:, :, i]
    return result


def sdv_components(fields):
    return {
        key.upper(): values
        for field, group in fields.items()
        if field.upper().startswith("SDV")
        for key, values in group.items()
    }


def pack_sdvs(name, keys, components, node_index):
    missing = [key for key in keys if key not in components]
    if missing:
        raise ValueError(f"Missing SDVs for {name}: {', '.join(missing)}")
    return np.column_stack([component_array(components[k], node_index) for k in keys])


def orientation_from_sdv(components, node_index, axes):
    """Group explicitly chosen nodal SDVs into material axes, without normalization."""
    if not components:
        return {}  # For example, an eigenmode with only displacement.
    return {name: pack_sdvs(name, keys, components, node_index) for name, keys in axes}


def vtk_fields(fields, node_ids, node_index, axes=(), engineering_shear=False,
               invariants_from=(), sdv_tensors=(), sdv_fields=(), raw_sdvs=False,
               computed_invariants=None):
    point_data = {"FRD_node_id": (node_ids, ())}
    manifest = {}
    field_names = {field.upper() for field in fields}

    def add(name, values, labels=()):
        unique = name
        number = 2
        while unique in point_data:
            unique = f"{name}__{number}"
            number += 1
        point_data[unique] = (values, labels)
        return unique

    def describe_tensor(field, tensor, kind, symmetric, directions=False):
        selected = field in invariants_from
        if not (selected or directions):
            return []
        if not symmetric:
            transpose = tensor.swapaxes(1, 2)
            symmetric = np.allclose(tensor, transpose, rtol=1e-8, atol=0.0, equal_nan=True)
            if symmetric:
                tensor = 0.5 * (tensor + transpose)
        if not symmetric:
            if selected:
                raise ValueError(f"{field} is not symmetric; cannot calculate its invariants")
            return []
        results = principal_results(tensor, kind, invariants=selected, directions=directions)
        if selected and computed_invariants is not None:
            computed_invariants.add(field)
        return [add(f"{field}_{key}", values, tuple("XYZ") if values.ndim == 2 else ())
                for key, values in results.items()]

    for field, components in fields.items():
        name = field.upper()
        if name.startswith("SDV") and not raw_sdvs:
            manifest[field] = {"components": list(components), "vtk_arrays": []}
            continue
        kind = "stress" if name in STRESS_FIELDS else "strain" if name in STRAIN_FIELDS else None
        keys, symmetric = tensor_components(components, kind is not None)
        consumed = []
        output = []
        vector = None
        if keys:
            packed = np.column_stack([component_array(components[key], node_index) for key in keys])
            if symmetric:
                if kind == "strain" and engineering_shear:
                    packed[:, 3:] *= 0.5
                tensor = packed[:, SYMMETRIC_TO_VTK].reshape(-1, 3, 3)
            else:
                tensor = packed.reshape(-1, 3, 3)
                if kind == "strain" and engineering_shear:
                    tensor[:, ~np.eye(3, dtype=bool)] *= 0.5
            output.append(add(field, tensor.reshape(-1, 9), TENSOR_LABELS))
            consumed = keys
            paired = bool(field_names.intersection(COMPLEX_FIELDS.get(name, ())))
            if name not in IMAGINARY_FIELDS and not paired:
                output.extend(describe_tensor(
                    field, tensor, kind, symmetric, directions=name in {"STRESS", "TOSTRAIN"}
                ))
        else:
            keys = vector_components(name, components)
            if keys:
                vector = np.column_stack([component_array(components[key], node_index) for key in keys])
                output.append(add(field, vector, tuple("XYZ")))
                consumed = keys
        for key, values in components.items():
            if key in consumed:
                continue
            # Keep calculated FRD descriptor names distinct from actual nodal
            # values. A descriptor with no samples does not make a VTK array.
            if not values:
                continue
            scalar = component_array(values, node_index)
            if (vector is not None and key.upper() in {"ALL", "MAG", "MAGNITUDE"}
                    and np.allclose(scalar, np.linalg.norm(vector, axis=1),
                                    rtol=3e-5, atol=0.0, equal_nan=True)):
                continue
            scalar_name = field if len(components) == 1 else f"{field}_{key}"
            if name == "SDV" and re.fullmatch(r"SDV\d+", key.upper()):
                scalar_name = key
            output.append(add(scalar_name, scalar))
        manifest[field] = {"components": list(components), "vtk_arrays": output}

    sdv_mappings = [*sdv_tensors, *sdv_fields]
    if axes or sdv_mappings:
        sdvs = sdv_components(fields)
        for name, vector in orientation_from_sdv(sdvs, node_index, axes).items():
            if name in point_data:
                raise ValueError(f"SDV mapping name {name} conflicts with an existing array")
            add(name, vector, tuple("XYZ"))
        if sdvs:
            for name, kind, keys in sdv_mappings:
                if name in point_data:
                    raise ValueError(f"SDV mapping name {name} conflicts with an existing array")
                packed = pack_sdvs(name, keys, sdvs, node_index)
                count = len(keys)
                if count == 1:
                    add(name, packed[:, 0])
                elif count == 3:
                    add(name, packed, tuple("XYZ"))
                else:
                    if kind == "strain-engineering":
                        packed[:, 3:] *= 0.5
                    symmetric = count == 6
                    if symmetric:
                        packed = packed[:, SYMMETRIC_TO_VTK]
                    tensor = packed.reshape(-1, 3, 3)
                    add(name, tensor.reshape(-1, 9), TENSOR_LABELS)
                    measure = "strain" if kind == "strain-engineering" else kind
                    describe_tensor(name, tensor, measure, symmetric)
    return point_data, manifest



@dataclass(frozen=True)
class FailureOptions:
    source: str
    strengths: tuple = ()
    interactions: tuple = ()

    def __post_init__(self):
        if self.strengths or self.interactions:
            if len(self.strengths) != 9 or len(self.interactions) != 3:
                raise ValueError("Tsai-Wu requires nine strengths and three interactions")
            if not np.isfinite(self.strengths).all() or min(self.strengths) <= 0:
                raise ValueError("All Tsai-Wu strengths must be positive finite magnitudes")
            if not np.isfinite(self.interactions).all() or max(map(abs, self.interactions)) > 1:
                raise ValueError("Tsai-Wu normalized interactions must be finite and in [-1, 1]")
            f12, f13, f23 = self.interactions
            quadratic = np.array([[1, f12, f13], [f12, 1, f23], [f13, f23, 1]])
            if np.linalg.eigvalsh(quadratic)[0] < -1e-12:
                raise ValueError("Tsai-Wu interactions give a nonconvex quadratic form")


def composite_fields(options, arrays, fields, headers, sdv_stress_names):
    """Return nodal screening measures in the material frame."""
    name = options.source
    if name not in arrays or any(
        header.mode > 0 or str(header.analysis).strip().upper() in {"MODAL", "FREQUENCY"}
        for header in headers.values()
    ):
        return {}, None
    if name in sdv_stress_names and name in fields:
        raise ValueError(f"{name} names both an FRD field and an SDV stress tensor")
    source, labels = arrays[name]
    if labels != TENSOR_LABELS:
        raise ValueError(f"{name} is present but is not a complete stress tensor")
    if name not in sdv_stress_names and (
        name.upper() in IMAGINARY_FIELDS or
        {field.upper() for field in fields}.intersection(COMPLEX_FIELDS.get(name.upper(), ()))
    ):
        return {}, None

    tensor = source.reshape(-1, 3, 3)
    if not np.allclose(tensor, tensor.swapaxes(1, 2), rtol=1e-8, atol=0.0, equal_nan=True):
        raise ValueError(f"{name} is not symmetric")
    valid = np.isfinite(tensor).all(axis=(1, 2))
    # Mask incomplete rows consistently in each diagnostic.
    analysed = tensor[valid]
    normal = np.diagonal(analysed, axis1=1, axis2=2)
    s22, s33 = normal[:, 1:].T
    s23 = analysed[:, 1, 2]
    fields_out = {}

    def add(suffix, values, labels=()):
        key = f"{name}_{suffix}"
        if key in arrays:
            raise ValueError(f"Failure output would overwrite {key}")
        fields_out[key] = (values, labels)

    def add_scalar(suffix, sampled):
        full = np.full(len(tensor), np.nan)
        full[valid] = sampled
        add(suffix, full)

    add_scalar("transverse_normal_stress_magnitude", np.hypot(s22, s33))
    centre = 0.5 * (s22 + s33)
    radius = np.hypot(0.5 * (s22 - s33), s23)
    add_scalar("transverse_principal_max", centre + radius)
    add_scalar("transverse_principal_min", centre - radius)
    if options.strengths:
        strengths = np.asarray(options.strengths)
        tensile, compressive = strengths[:6].reshape(3, 2).T
        shear = strengths[6:]
        shear_stress = analysed[:, (0, 0, 1), (1, 2, 2)]
        scaled = normal / (np.sqrt(tensile) * np.sqrt(compressive))
        n1, n2, n3 = scaled.T
        f12, f13, f23 = options.interactions
        index = (normal @ (1 / tensile - 1 / compressive)
                 + np.sum(scaled**2, axis=1)
                 + 2 * (f12 * n1 * n2 + f13 * n1 * n3 + f23 * n2 * n3)
                 + np.sum((shear_stress / shear)**2, axis=1))
        add_scalar("tsai_wu_index", index)
    return fields_out, {"source": name, "frame": "local",
                        "strengths": options.strengths, "interactions": options.interactions,
                        "valid_points": int(valid.sum()), "total_points": len(tensor)}

def result_metadata(step, headers, manifest):
    """Keep per-field header data and promote agreed modal metadata to the VTU."""
    for name, summary in manifest.items():
        header = headers.get(name)
        if header is None:
            continue
        summary.update(analysis=str(header.analysis), mode=int(header.mode))
        value = float(header.value)
        if np.isfinite(value):
            summary["value"] = value
    field_data = {"FRD_result_step": step}
    modes = {item["mode"] for item in manifest.values() if item.get("mode", 0) > 0}
    modal = [item for item in manifest.values() if item.get("mode", 0) > 0]
    if len(modes) == 1:
        field_data["mode_number"] = modes.pop()
        frequencies = {item["value"] for item in modal if "value" in item}
        if len(frequencies) == 1:
            field_data["frequency_hz"] = frequencies.pop()
    elif not modes:
        values = {item["value"] for item in manifest.values() if "value" in item}
        if len(values) == 1:
            field_data["FRD_result_value"] = values.pop()
    return field_data


def write_vtu(path, mesh, point_data, field_data, compression):
    # Keep both the arrays and their VTK wrappers alive until Write completes.
    points, offsets, connectivity, types, cell_data = mesh
    vtk_points_data = numpy_to_vtk(points)
    vtk_offsets = numpy_to_vtkIdTypeArray(offsets)
    vtk_connectivity = numpy_to_vtkIdTypeArray(connectivity)
    vtk_types = numpy_to_vtk(types)
    vtk_points = vtkPoints()
    vtk_points.SetData(vtk_points_data)
    vtk_cells = vtkCellArray()
    vtk_cells.SetData(vtk_offsets, vtk_connectivity)
    dataset = vtkUnstructuredGrid()
    dataset.SetPoints(vtk_points)
    dataset.SetCells(vtk_types, vtk_cells)
    keep_alive = []

    def add_array(target, name, values, labels=()):
        array = numpy_to_vtk(np.ascontiguousarray(values))
        array.SetName(name)
        for i, label in enumerate(labels):
            array.SetComponentName(i, label)
        target.AddArray(array)
        keep_alive.append(array)

    for name, (values, labels) in point_data.items():
        add_array(dataset.GetPointData(), name, values, labels)
    for name, values in cell_data.items():
        add_array(dataset.GetCellData(), name, values)
    for name, value in field_data.items():
        add_array(dataset.GetFieldData(), name, np.array([value]))
    if "DISP" in point_data and point_data["DISP"][0].shape == (len(points), 3):
        dataset.GetPointData().SetActiveVectors("DISP")
    if "STRESS" in point_data and point_data["STRESS"][0].shape == (len(points), 9):
        dataset.GetPointData().SetActiveTensors("STRESS")

    temporary = path.with_suffix(".vtu.part")
    writer = vtkXMLUnstructuredGridWriter()
    writer.SetFileName(str(temporary))
    writer.SetInputData(dataset)
    writer.SetDataModeToAppended()
    writer.EncodeAppendedDataOff()
    writer.SetHeaderTypeToUInt64()
    if compression == "lz4":
        writer.SetCompressorTypeToLZ4()
    elif compression == "none":
        writer.SetCompressorTypeToNone()
    else:
        writer.SetCompressorTypeToZLib()
    try:
        if writer.Write() != 1 or writer.GetErrorCode() != 0:
            raise OSError(f"Failed to write {path}")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def export(reader, out, stem, *, selected_steps=None, axes=(), workers=1,
           engineering_shear=False, invariants_from=(), compression="lz4", sdv_tensors=(),
           failure=None, sdv_fields=(), raw_sdvs=False):
    """Write VTK frames and return the PVD path for an already loaded FrdReader.

    Set selected_steps to FRD result-step IDs to export a subset. Entries in
    sdv_fields are (name, kind, component_labels) tuples. Use None for kind
    when no stress or strain convention applies, as in
    ("density", None, ("SDV13",)).
    """
    nodes, elements, results = reader.nodes, reader.elements, reader.values
    metadata = getattr(reader, "metadata", None)
    if not nodes or not elements or not results:
        raise ValueError("No complete mesh and nodal results were exposed by FrdReader")
    if workers < 1:
        raise ValueError("workers must be at least one")
    steps = sorted(results) if selected_steps is None else sorted(set(selected_steps))
    if not steps:
        raise ValueError("Select at least one result step")
    missing = set(steps).difference(results)
    if missing:
        raise ValueError(f"Unknown FRD steps {sorted(missing)}; available steps: {sorted(results)}")
    invariants_from = frozenset(invariants_from)
    if (axes or sdv_tensors or sdv_fields) and not any(
        field.upper().startswith("SDV") for step in steps for field in results[step]
    ):
        raise ValueError("SDV mapping requested, but the selected steps have no SDV fields")

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    mesh, node_ids, node_index = build_mesh(nodes, elements)
    del nodes, elements

    sdv_stress_names = {name for name, kind, _ in (*sdv_tensors, *sdv_fields) if kind == "stress"}
    if failure and failure.source not in sdv_stress_names:
        if failure.source.upper() not in STRESS_FIELDS:
            raise ValueError("Select a standard stress field or an SDV mapping with kind stress")

    def export_step(step):
        computed_invariants = set()
        arrays, manifest = vtk_fields(
            results[step], node_ids, node_index, axes, engineering_shear, invariants_from,
            sdv_tensors, sdv_fields, raw_sdvs, computed_invariants,
        )
        headers = (metadata or {}).get(step, {})
        scalars = result_metadata(step, headers, manifest)
        failure_info = None
        if failure:
            measures, failure_info = composite_fields(failure, arrays, results[step], headers,
                                                     sdv_stress_names)
            arrays.update(measures)
        mode = scalars.get("mode_number")
        mode_label = f"_mode_{mode:03d}" if mode is not None else ""
        filename = f"{stem}_step_{step:04d}{mode_label}.vtu"
        write_vtu(out / filename, mesh, arrays, scalars, compression)
        return {"frd_result_step": step, "file": filename, "fields": manifest,
                "field_data": scalars, "point_arrays": list(arrays), "failure": failure_info,
                "invariants_from": sorted(computed_invariants)}

    if workers > 1 and len(steps) > 1:
        with ThreadPoolExecutor(max_workers=min(workers, len(steps))) as pool:
            index = list(pool.map(export_step, steps))
    else:
        index = [export_step(step) for step in steps]

    computed = {field for item in index for field in item["invariants_from"]}
    missing_invariants = invariants_from - computed
    if missing_invariants:
        raise ValueError(f"No real symmetric tensor found for: {', '.join(sorted(missing_invariants))}")

    if failure and not any(item["failure"] and item["failure"]["valid_points"] for item in index):
        raise ValueError(f"No usable real, nonmodal samples for stress field {failure.source}")

    pvd = ET.Element("VTKFile", type="Collection", version="0.1", byte_order="LittleEndian")
    collection = ET.SubElement(pvd, "Collection")
    for item in index:
        ET.SubElement(collection, "DataSet", timestep=str(item["frd_result_step"]),
                      group="", part="0", file=item["file"])
    ET.indent(pvd)
    ET.ElementTree(pvd).write(out / f"{stem}.pvd", encoding="utf-8", xml_declaration=True)
    (out / f"{stem}_datasets.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return out / f"{stem}.pvd"



def sdv_labels(tokens):
    """Expand explicit SDV labels and inclusive ascending ranges."""
    labels = []

    def number(token):
        match = re.fullmatch(r"(?:SDV)?([1-9][0-9]*)", token.upper())
        if not match:
            raise ValueError(f"Invalid SDV component: {token}")
        return int(match[1])

    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if ":" in token:
            bounds = token.split(":")
            if len(bounds) != 2:
                raise ValueError(f"Invalid SDV range: {token}")
        elif index < len(tokens) and tokens[index].lower() == "to":
            if index + 1 == len(tokens):
                raise ValueError("An SDV range needs an end after 'to'")
            bounds = (token, tokens[index + 1])
            index += 2
        else:
            bounds = (token, token)
        first, last = map(number, bounds)
        if first > last:
            raise ValueError("SDV ranges must be ascending")
        if len(labels) + last - first + 1 > 9:
            raise ValueError("An SDV mapping can have at most nine components")
        labels.extend(f"SDV{i}" for i in range(first, last + 1))
    return labels


def parse_sdv_mapping(name, tokens, allowed_counts):
    kinds = {"stress", "strain", "strain-engineering"}
    kind = tokens[0] if tokens and tokens[0] in kinds else None
    labels = sdv_labels(tokens[1:] if kind else tokens)
    if len(labels) not in allowed_counts or (kind and len(labels) != 6):
        expected = "six" if kind else " or ".join(map(str, allowed_counts))
        raise ValueError(f"SDV mapping {name} requires {expected} components")
    return name, kind, labels


def main():
    parser = argparse.ArgumentParser(
        description="Convert CalculiX FRD results to VTK for ParaView.",
        epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("frd", type=Path)
    parser.add_argument("output_directory", type=Path)
    parser.add_argument("--step", type=int, action="append", help="FRD result step ID, repeatable")
    parser.add_argument("--workers", type=int, default=1, help="parallel frame exporters (default: 1)")
    parser.add_argument("--compression", choices=("lz4", "zlib", "none"), default="lz4")
    parser.add_argument("--get-invariants-from", action="append", nargs="+", metavar="FIELD",
                        help="space-separated tensor names for scalar invariants; repeatable")
    parser.add_argument("--raw-sdvs", action="store_true", help="also export all original SDV scalars")
    parser.add_argument("--strain-shear", choices=("tensor", "engineering"), default="tensor",
                        help="convention for source strain components (default: tensor)")
    axis_group = parser.add_mutually_exclusive_group()
    axis_group.add_argument("--axes-from-sdv", action="store_true", help="beam preset: group SDV1–9")
    axis_group.add_argument("--sdv-axis", action="append", nargs="+", metavar="ARG",
                            help="custom vector from three SDV numbers or labels, repeatable")
    parser.add_argument("--sdv-tensor", action="append", nargs="+", metavar="ARG",
                        help="NAME [KIND] COMPONENTS; repeatable tensor mapping")
    parser.add_argument("--sdv-field", action="append", nargs="+", metavar="ARG",
                        help="NAME [KIND] COMPONENTS; repeatable scalar, vector or tensor mapping")
    parser.add_argument("--failure-stress", metavar="FIELD",
                        help="stress tensor already in material axes, from standard output or SDVs")
    parser.add_argument("--tsai-wu-strengths", type=float, nargs=9,
                        metavar=("T1", "C1", "T2", "C2", "T3", "C3", "S12", "S13", "S23"),
                        help="nine positive strength magnitudes in the stress units of the model")
    parser.add_argument("--tsai-wu-interactions", type=float, nargs=3,
                        metavar=("F12_STAR", "F13_STAR", "F23_STAR"),
                        help="three dimensionless interaction coefficients; use explicit zeros if assumed")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least one")
    if not args.frd.is_file():
        parser.error(f"file not found: {args.frd}")

    try:
        # Keep the older axis/tensor options as aliases for existing commands.
        axes = []
        if args.axes_from_sdv:
            axes = [(f"UMAT_axis_{axis + 1}", [f"SDV{3 * axis + i}" for i in (1, 2, 3)])
                    for axis in range(3)]
        elif args.sdv_axis:
            for name, *tokens in args.sdv_axis:
                _, _, labels = parse_sdv_mapping(name, tokens, (3,))
                axes.append((name, labels))
        sdv_tensors = [parse_sdv_mapping(name, tokens, (6, 9))
                       for name, *tokens in args.sdv_tensor or ()]
        sdv_fields = [parse_sdv_mapping(name, tokens, (1, 3, 6, 9))
                      for name, *tokens in args.sdv_field or ()]
    except ValueError as error:
        parser.error(str(error))
    names = [entry[0] for entry in (*axes, *sdv_tensors, *sdv_fields)]
    if any(not name for name in names) or len(names) != len(set(names)):
        parser.error("SDV output names must be nonempty and unique")

    failure = None
    if args.failure_stress:
        if args.failure_stress.upper() in STRESS_FIELDS and args.failure_stress in names:
            parser.error("Use a distinct name for each custom SDV stress tensor")
        try:
            failure = FailureOptions(
                args.failure_stress,
                tuple(args.tsai_wu_strengths or ()), tuple(args.tsai_wu_interactions or ()),
            )
        except ValueError as error:
            parser.error(str(error))
    elif args.tsai_wu_strengths or args.tsai_wu_interactions:
        parser.error("Failure options require --failure-stress")

    reader = FrdReader()
    reader.read(str(args.frd))
    try:
        path = export(reader, args.output_directory, args.frd.stem, selected_steps=args.step,
                      axes=axes, workers=args.workers, engineering_shear=args.strain_shear == "engineering",
                      invariants_from=(name for group in args.get_invariants_from or ()
                                       for name in group),
                      compression=args.compression, sdv_tensors=sdv_tensors, sdv_fields=sdv_fields,
                      failure=failure, raw_sdvs=args.raw_sdvs)
    except (ValueError, KeyError) as error:
        parser.exit(1, f"Export failed: {error}\n")
    print(f"Open {path} in ParaView.")


if __name__ == "__main__":
    main()
