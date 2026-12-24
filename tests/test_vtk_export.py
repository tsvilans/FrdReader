"""Integration test for the optional ParaView exporter."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from test_dynamic_results import make_frd


class PackageImportTest(unittest.TestCase):
    def test_import_lists_exporter_without_loading_it(self):
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(
                [
                    sys.executable, "-c",
                    "import sys, pyfrd; "
                    "assert 'frd_to_vtk' in dir(pyfrd); "
                    "assert 'pyfrd.frd_to_vtk' not in sys.modules",
                ],
                cwd=directory,
                check=True,
            )


@unittest.skipUnless(importlib.util.find_spec("vtkmodules"), "requires the pyfrd[vtk] extra")
class VtkExportTest(unittest.TestCase):
    def test_exporter_is_available_after_importing_pyfrd(self):
        import pyfrd

        self.assertTrue(callable(pyfrd.frd_to_vtk.export))

    def test_cli_exports_static_sdvs_and_modal_metadata(self):
        from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridReader

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.frd"
            out = Path(directory) / "vtk"
            make_frd(path, binary=True)
            subprocess.run(
                [
                    sys.executable, "-W", "error::RuntimeWarning",
                    "-m", "pyfrd.frd_to_vtk", str(path), str(out),
                    "--workers", "2", "--sdv-field", "density", "SDV13",
                    "--sdv-field", "material_axis", "SDV14:SDV16",
                    "--sdv-field", "stress_local", "stress", "SDV1:SDV6",
                ],
                cwd=directory,
                check=True,
                capture_output=True,
                text=True,
            )

            entries = ET.parse(out / "results.pvd").findall("./Collection/DataSet")
            self.assertEqual([entry.get("timestep") for entry in entries], ["1", "2", "3"])
            manifest = json.loads((out / "results_datasets.json").read_text(encoding="utf-8"))
            self.assertEqual([item["file"] for item in manifest], [entry.get("file") for entry in entries])

            for entry, mode, frequency in zip(entries, (0, 1, 2), (None, 43.72906546, 47.88321163)):
                reader = vtkXMLUnstructuredGridReader()
                reader.SetFileName(str(out / entry.get("file")))
                reader.Update()
                grid = reader.GetOutput()
                self.assertEqual(grid.GetNumberOfPoints(), 4)
                self.assertEqual(grid.GetNumberOfCells(), 1)
                point_data = grid.GetPointData()
                field_data = grid.GetFieldData()
                self.assertEqual(point_data.GetArray("FRD_node_id").GetValue(0), 3)
                self.assertEqual(point_data.GetArray("DISP").GetNumberOfComponents(), 3)
                if mode:
                    self.assertEqual(field_data.GetArray("mode_number").GetValue(0), mode)
                    self.assertAlmostEqual(field_data.GetArray("frequency_hz").GetValue(0), frequency)
                    self.assertIsNone(point_data.GetArray("density"))
                else:
                    self.assertEqual(field_data.GetArray("FRD_result_value").GetValue(0), 1.0)
                    self.assertEqual(point_data.GetArray("density").GetValue(0), 106.0)
                    self.assertEqual(
                        point_data.GetArray("material_axis").GetTuple3(0),
                        (106.25, 106.5, 106.75),
                    )
                    self.assertEqual(
                        point_data.GetArray("stress_local").GetTuple9(0),
                        (103.0, 103.75, 104.0, 103.75, 103.25, 104.25, 104.0, 104.25, 103.5),
                    )
