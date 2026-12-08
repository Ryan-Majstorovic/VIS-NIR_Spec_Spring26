"""Known-answer host checks using the production parser, frame builders and buffers."""
import math
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch
import zlib

import numpy as np

from backend.core.session_manager import SessionManager
from backend.device.protocol import try_parse_binary_frame
from backend.models.config import CalibrationConfig, DeviceConfig, PixelMappingPoint, SaturationPlotReference, SaturationReference
from backend.models.frames import BinaryFramePacket, SpectrumFrame
from backend.processing.calibration_manager import CalibrationManager
from backend.processing.spectrum_builder import SpectrumBuilder
from backend.storage.binary_capture import DenseFrameProcessor

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Spectrometer-COM-Inspector"))
from spectrometer_com_inspector import Ccd1FrameCounter, print_summary


def frame_bytes(samples, *, start=0, active=None, exposure=100, payload_bytes=None, frame_id=0xffffffff):
    count = len(samples)
    payload = np.asarray(samples, dtype="<u2").tobytes()
    header = struct.pack("<4sBBHIHHHHIII", b"CCD1", 3, 1, 0, frame_id, count,
                         start, count if active is None else active, 1,
                         len(payload) if payload_bytes is None else payload_bytes,
                         exposure, 0x00010002)
    body = header + payload
    return body + struct.pack("<I", zlib.crc32(body))


class SoftwareRequirementTests(unittest.TestCase):
    def test_inspector_rate_counts_only_complete_effective_frames(self):
        counter = Ccd1FrameCounter()
        valid = frame_bytes([400]*3694, start=32, active=3648, frame_id=1)
        short_active = frame_bytes([400]*3694, start=32, active=3647, frame_id=2)
        counter.feed(valid + short_active + valid[:32])
        with patch("spectrometer_com_inspector.time.monotonic", return_value=10.0), redirect_stdout(StringIO()) as report:
            print_summary(counter, started_at=9.0, require_125fps=False)
        self.assertIn("fps=1.0 | total=1 |", report.getvalue())
        # A later valid frame and ample throughput must not hide the earlier geometry error.
        counter = Ccd1FrameCounter()
        counter.feed(short_active + frame_bytes([400]*3694, start=32, active=3648, frame_id=3))
        with patch("spectrometer_com_inspector.time.monotonic", return_value=1.0), redirect_stdout(StringIO()):
            self.assertEqual(print_summary(counter, started_at=0.999, require_125fps=True), 1)

    def test_inspector_detects_missing_frame_across_32_bit_counter_wrap(self):
        counter = Ccd1FrameCounter()
        for frame_id in (0xfffffffe, 0, 1):
            counter.feed(frame_bytes([400]*3694, start=32, active=3648, frame_id=frame_id))
        self.assertEqual(counter.stats.missed_frames, 1)
        self.assertEqual(counter.stats.sequence_errors, 0)
        clean = Ccd1FrameCounter()
        for frame_id in (0xfffffffe, 0xffffffff, 0, 1):
            clean.feed(frame_bytes([400]*3694, start=32, active=3648, frame_id=frame_id))
        self.assertEqual((clean.stats.missed_frames, clean.stats.sequence_errors), (0, 0))
        with patch("spectrometer_com_inspector.time.monotonic", return_value=1.0), redirect_stdout(StringIO()):
            self.assertEqual(print_summary(clean, started_at=0.97, require_125fps=True), 0)

    def test_payload_length_and_sample_count_boundaries(self):
        for count in (1, 8192):
            with self.subTest(count=count):
                data = frame_bytes([123] * count)
                self.assertEqual(try_parse_binary_frame(data[:-1]), (None, 0))
                frame, consumed = try_parse_binary_frame(data + b"suffix")
                self.assertEqual(consumed, len(data))
                self.assertEqual(frame.adc_counts.tolist(), [123] * count)
        for data in (frame_bytes([]), frame_bytes([0] * 8193),
                     frame_bytes([12, 34], payload_bytes=3), frame_bytes([12, 34], payload_bytes=5)):
            with self.subTest(length=len(data), payload_bytes=data[20:24]):
                frame, consumed = try_parse_binary_frame(data)
                self.assertIsNone(frame)
                self.assertGreater(consumed, 0)

    def test_production_packet_preserves_full_active_pixel_order(self):
        values = list(range(3694))
        for us in (10, 100, 8000, 8001, 5_000_000):
            with self.subTest(exposure=us):
                data = frame_bytes(values, start=32, active=3648, exposure=us)
                frame, consumed = try_parse_binary_frame(data)
                self.assertEqual(consumed, 7424)
                self.assertEqual((frame.frame_counter, frame.integration_us, frame.timing_profile_id),
                                 (0xffffffff, us, 0x00010002))
                self.assertEqual((frame.effective_start, frame.effective_count), (32, 3648))
                self.assertEqual(frame.adc_counts[32:3680].tolist(), list(range(32, 3680)))

    def test_recorded_voltage_uses_configured_adc_bits_and_reference(self):
        for bits, reference in ((12, 3.3), (10, 2.5)):
            with self.subTest(bits=bits):
                maximum = 2**bits - 1
                device = DeviceConfig(adc_resolution_bits=bits, adc_reference_volts=reference,
                                      sample_count=3, effective_start_index=0, effective_sample_count=3)
                frame = BinaryFramePacket(1, 3, 0, 3, 1, np.array([maximum, maximum-1, 0]), 123)
                config = CalibrationConfig(apply_dark_subtraction=False)
                record = DenseFrameProcessor(device, config).build_record(frame)
                np.testing.assert_allclose(record.volts, [0, reference / maximum, reference], rtol=1e-6)

    def test_matching_dark_offsets_and_zero_floor_in_live_and_recording(self):
        raw = np.full(3694, 100, dtype=np.uint16)
        raw[32:35] = [67, 123, 100]
        frame = BinaryFramePacket(1, 3694, 32, 3648, 1, raw, 123, integration_us=100, timing_profile_id=7)
        config = CalibrationConfig(dark_offset_counts=[0]*32 + [2, 3, 5],
                                   dark_integration_us=100, dark_timing_profile_id=7)
        device = DeviceConfig()
        live = SpectrumBuilder(CalibrationManager(config), device).build_from_frame(frame)
        record = DenseFrameProcessor(device, config).build_record(frame)
        self.assertEqual(live.dark_reference_count, 100)
        self.assertEqual(record.processed_adc_count[32:35].tolist(), [35, 0, 5])
        np.testing.assert_allclose(live.live_display_counts[32:35], [35/102, 0, 5/105])

    def test_spectrogram_all_256_bins_use_only_contiguous_active_samples(self):
        # One full-scale light pixel at the last index of each bin. Dummy pixels are also bright.
        raw = np.zeros(3694, dtype=np.uint16)
        raw[32:3680] = 4095
        expected = []
        for col in range(256):
            start, stop = col * 3648 // 256, (col + 1) * 3648 // 256
            if col % 3 == 1:
                raw[32 + stop - 1] = 0
                expected.append(0.15 + 0.85 / math.sqrt(stop - start))
            else:
                expected.append(0)
        frame = BinaryFramePacket(1, 3694, 32, 3648, 1, raw, 123)
        config = CalibrationConfig(apply_dark_subtraction=False)
        result = SpectrumBuilder(CalibrationManager(config), DeviceConfig()).build_from_frame(frame)
        self.assertEqual(len(result.spectrogram_row), 256)
        np.testing.assert_allclose(result.spectrogram_row, expected, atol=1e-12)

    def test_waterfall_default_saturation_scale_clips_at_both_bounds(self):
        builder = SpectrumBuilder(CalibrationManager(CalibrationConfig()), DeviceConfig())
        normalized = builder._normalize_spectrogram_signal([-1, 1, 2, 3, 0],
                                                         saturation_reference_counts=[2, 2, 2, 2, 0])
        self.assertEqual(normalized.tolist(), [0, 0.5, 1, 1, 0])


    def test_bias_reference_is_the_per_pixel_mean_of_covered_frames(self):
        bias = CalibrationManager(CalibrationConfig()).capture_bias_from_frames(
            [[1, 10, 28], [2, 17, 33], [4, 21, 35]])
        np.testing.assert_allclose(bias, [7/3, 16, 32])

    def test_recent_raw_frames_and_compact_history_evict_independently(self):
        history = SessionManager(max_frames=2, max_spectrogram_frames=3)
        for i in range(5):
            history.append_frame(SpectrumFrame(frame_id=i, adc_counts=[10+i], spectrogram_row=[i/5]))
        self.assertEqual([(f.frame_id, f.adc_counts) for f in history.frames()], [(3, (13,)), (4, (14,))])
        rows = history.spectrogram_frames()
        self.assertEqual([(r.frame_id, r.spectrogram_row) for r in rows], [(2, (0.4,)), (3, (0.6,)), (4, (0.8,))])
        self.assertTrue(all(not hasattr(r, "adc_counts") for r in rows))
        self.assertEqual(history.status().dropped_frames, 3)

    def test_quadratic_map_uses_detector_indices_and_least_squares(self):
        # Quadratic plus residuals orthogonal to 1, x and x² at x=0..3.
        points = [PixelMappingPoint(pixel_index=x, wavelength_nm=500+2*x+x*x+residual)
                  for x, residual in enumerate([-1, 3, -3, 1])]
        manager = CalibrationManager(CalibrationConfig())
        device = DeviceConfig(effective_start_index=2, effective_sample_count=20)
        coefficients = manager.fit_wavelength_coefficients(points, fit_order=2, device_config=device)
        np.testing.assert_allclose(coefficients, [500, 2, 1], atol=1e-10)
        manager.update_config(CalibrationConfig(wavelength_coefficients=coefficients))
        wavelengths, _, _ = manager.apply([2, 10, 21], [100]*3, device)
        np.testing.assert_allclose(wavelengths, [508, 620, 983], atol=1e-9)
