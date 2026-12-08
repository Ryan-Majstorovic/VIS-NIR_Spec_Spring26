"""Known-answer checks from the documented correction equations and operator manual."""
import unittest

from backend.models.config import CalibrationConfig, DeviceConfig, SpectralResponsePoint
from backend.processing.calibration_manager import CalibrationManager
from backend.processing.dark_subtraction import estimate_dark_level
from backend.processing.intensity_correction import apply_intensity_correction
from backend.storage.binary_capture import DenseFrameProcessor


class DocumentedCorrectionsTests(unittest.TestCase):
    def setUp(self):
        # Relative to 503 nm, the four responses are 0.0002, 0.001, 0.002 and 1.
        # A small raw reference also catches a floor applied before normalization.
        reference = 2.0 ** -12  # Power-of-two scaling preserves the exact float boundary.
        self.config = CalibrationConfig(
            apply_quantum_efficiency_correction=True,
            wavelength_coefficients=[500, 1],
            quantum_efficiency_points=[
                SpectralResponsePoint(wavelength_nm=500, relative_value=reference * 0.0002),
                SpectralResponsePoint(wavelength_nm=501, relative_value=reference * 0.001),
                SpectralResponsePoint(wavelength_nm=502, relative_value=reference * 0.002),
                SpectralResponsePoint(wavelength_nm=503, relative_value=reference),
            ],
            quantum_efficiency_normalization_wavelength_nm=503,
        )

    def test_live_response_divisor_respects_documented_minimum(self):
        manager = CalibrationManager(self.config)
        curve = manager.build_quantum_efficiency_curve([500, 501, 502, 503])
        for divisor, expected in zip(curve, [0.001, 0.001, 0.002, 1.0], strict=True):
            self.assertAlmostEqual(divisor, expected, places=12)
        _, volts, corrected = manager.apply(range(4), [100] * 4, DeviceConfig())
        for gain, expected in zip(corrected / volts, [1000, 1000, 500, 1], strict=True):
            self.assertAlmostEqual(gain, expected)

    def test_recording_response_gain_respects_documented_maximum(self):
        processor = DenseFrameProcessor(DeviceConfig(), self.config)
        self.assertSequenceEqual(processor.static_data.qe_correction[:4].tolist(),
                                 [1000, 1000, 500, 1])

    def test_zero_qe_response_and_interpolated_neighbor_in_live_and_recorded_spectra(self):
        self.config.quantum_efficiency_points = [
            SpectralResponsePoint(wavelength_nm=500, relative_value=0),
            SpectralResponsePoint(wavelength_nm=502, relative_value=0.8),
        ]
        self.config.quantum_efficiency_normalization_wavelength_nm = 502
        manager = CalibrationManager(self.config)
        device = DeviceConfig()
        _, volts, corrected = manager.apply(range(3), [100] * 3, device)
        recording = DenseFrameProcessor(device, self.config)

        # 500 nm has zero response, 501 nm is the midpoint, and 502 nm is the reference.
        for pixel, expected_gain in enumerate([1000, 2, 1]):
            self.assertAlmostEqual(corrected[pixel] / volts[pixel], expected_gain)
            self.assertEqual(recording.static_data.qe_correction[pixel], expected_gain)

    def test_short_flat_field_leaves_trailing_pixels_at_unity(self):
        result = apply_intensity_correction([5, 10, 15, 20], [2, 0.5])
        self.assertEqual(result.tolist(), [10, 5, 15, 20])

    def test_shielded_median_includes_index_28_and_excludes_both_neighbors(self):
        samples = [999] * 16 + list(range(13)) + [999]
        self.assertEqual(estimate_dark_level(samples, start_index=16, end_index=28), 6)
