"""Verify the documented acceptance calculations independently of physical instrument results."""
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "verification"))
from bench_metrics import check_record, compare_spectra, dark_improvement, peak_repeatability, wavelength_error
from run import DOCS, MATRIX, ROOT, requirements


class BenchCalculationTests(unittest.TestCase):
    def test_bench_disposition_requires_complete_record_matching_conditions_and_documented_limit(self):
        record = dict(test_id="CMP-1", date="2026-12-08", operator="fixture", sources_on=["lamp"],
                      reference_wavelengths_nm=[500], integration_us=100, calibration_map_version="fixture-A",
                      bench_configuration="fixture", uses_both_instruments=True, matched_conditions=True,
                      reference_csv="reference.csv", prototype_session_zip="prototype.zip",
                      documented_limit="absolute wavelength error <= 2 nm", disposition="Pass")
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            with self.assertRaisesRegex(ValueError, "artifact"):
                check_record(record, folder)
            (folder / "reference.csv").write_text("wavelength_nm,counts\n500,1\n")
            from zipfile import ZipFile
            with ZipFile(folder / "prototype.zip", "w") as archive:
                archive.writestr("frames.csv", "frame_id,raw_adc_count\n1,1\n")
            self.assertEqual(check_record(record, folder)["disposition"], "Pass")
            with self.assertRaisesRegex(ValueError, "operator"):
                check_record({**record, "operator": ""}, folder)
            for difference in ({"documented_limit": None}, {"matched_conditions": False}):
                with self.subTest(difference=difference):
                    with self.assertRaisesRegex(ValueError, "Inconclusive"):
                        check_record({**record, **difference}, folder)
                    self.assertEqual(check_record({**record, **difference, "disposition": "Inconclusive"},
                                                  folder)["disposition"], "Inconclusive")

    def test_embedded_matrix_links_resolve_to_specifications_code_and_planned_cases(self):
        rows, problems = requirements()
        self.assertFalse(problems, problems)
        matrix = MATRIX.read_text(encoding="utf-8")
        embedded = {key: row for key, row in rows.items() if row["page"].startswith("subsystems/embedded/")}
        self.assertTrue(embedded)
        for key, row in embedded.items():
            with self.subTest(key=key):
                section = matrix.split("Source: :doc:`/" + row["page"] + "`.", 1)[1].split("Source: :doc:", 1)[0]
                self.assertTrue(row["cases"].strip())
                spec = (DOCS / (row["page"] + ".rst")).read_text(encoding="utf-8")
                entry = section.split("   * - " + key + "\n", 1)[1].split("   * - ", 1)[0]
                for uuid in re.findall(r"``([\da-f-]{36})``", entry):
                    self.assertIn(".. _uuid-" + uuid + ":", spec)
                if row["page"].endswith("driver_board_and_sensor_interface"):
                    self.assertIn("board schematic/layout", section)
                else:
                    sources = re.findall(r"``(CCD-Driver-Code/[^`]+)``", section)
                    self.assertTrue(sources)
                    self.assertTrue(all((ROOT / path).is_file() for path in sources))

    def test_signed_wavelength_errors_and_inclusive_two_nm_limit(self):
        for error, expected in ((-2.01, False), (-2, True), (0, True), (2, True), (2.01, False)):
            with self.subTest(error=error):
                result = wavelength_error(500 + error, 500)
                self.assertAlmostEqual(result["error_nm"], error)
                self.assertEqual(result["passed"], expected)

    def test_paired_dark_rms_improvement_and_half_threshold(self):
        result = dark_improvement([0, 6, 8, 0], [0, 3, 4, 0])
        self.assertEqual(result, {"raw_rms": 5, "corrected_rms": 2.5, "improvement": 0.5, "passed": True})
        self.assertFalse(dark_improvement([3, 4], [3, 4])["passed"])
        with self.assertRaises(ValueError):
            dark_improvement([3, 4], [0])
        with self.assertRaises(ValueError):
            dark_improvement([0, 0], [0, 0])

    def test_spectrum_comparison_normalizes_interpolates_and_masks_reference(self):
        # Independent grids, descending prototype, masked equality and out-of-band sample.
        result = compare_spectra([504, 500], [20, 0], [499, 500, 501, 502, 503, 504],
                                 [5, 0, 1, 4, 2, 5], minimum_reference=0.2)
        self.assertEqual(result["wavelength_nm"], [502, 503, 504])
        self.assertEqual(result["ratio"], [0.625, 1.875, 1])
        self.assertAlmostEqual(result["max_abs_deviation"], 0.35)
        with self.assertRaises(ValueError):
            compare_spectra([500, 501], [1, 2], [700, 701], [1, 2], 0)

    def test_repeatability_reports_sample_sd_and_largest_adjacent_shift_in_both_units(self):
        # Reconnect series with a sign reversal; first-to-last displacement misses the largest jump.
        result = peak_repeatability([10, 14, 12], [500, 502, 501])
        self.assertEqual(result["pixel"], {"sample_sd": 2, "largest_adjacent_shift": 4})
        self.assertEqual(result["nm"], {"sample_sd": 1, "largest_adjacent_shift": 2})
        with self.assertRaises(ValueError):
            peak_repeatability([10], [500])
