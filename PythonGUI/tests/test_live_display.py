from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from backend.core.command_service import CommandService
from backend.core.session_manager import SessionManager
from backend.core.state_manager import StateManager
from backend.device.serial_transport import SerialTransport
from backend.models.config import CalibrationConfig, DeviceConfig, UserConfig
from backend.models.frames import BinaryFramePacket
from backend.processing.calibration_manager import CalibrationManager
from backend.processing.live_averaging import LiveAverager
from backend.processing.spectrum_builder import SpectrumBuilder
from backend.storage.config_store import ConfigStore
from frontend.log_spectrum import LogSpectrumScale
from frontend.spectrum_markers import marker_value


def detector_frame(frame_id, level=100, *, exposure=100, profile=65537, flags=1, count=4):
    return BinaryFramePacket(
        frame_counter=frame_id, sample_count=count, effective_start=0, effective_count=count,
        flags=flags, adc_counts=np.full(count, level, dtype=np.uint16), timestamp_ns=frame_id,
        integration_us=exposure, timing_profile_id=profile,
    )


class LiveAveragerTests(unittest.TestCase):
    def test_mean_keeps_fractional_counts_and_original_packet(self):
        averager = LiveAverager(4, 12)
        for index, code in enumerate((4095, 4094, 4093)):
            averager.accept(detector_frame(index, code))
            self.assertIsNone(averager.ready)
        last = detector_frame(3, 4093)
        averager.accept(last)
        group = averager.ready
        self.assertIs(group.last_packet, last)
        self.assertTrue(group.adc_clipped)
        np.testing.assert_array_equal(group.mean(), [4093.75] * 4)
        np.testing.assert_array_equal(last.adc_counts, [4093] * 4)

        averager.accept(detector_frame(4, 120))
        np.testing.assert_array_equal(group.mean(), [4093.75] * 4)
        averager.ready = None
        for index in (5, 6, 7):
            averager.accept(detector_frame(index, 120))
        np.testing.assert_array_equal(averager.ready.mean(), [120] * 4)
        self.assertFalse(averager.ready.adc_clipped)

    def test_clipping_survives_display_coalescing(self):
        averager = LiveAverager(1, 12)
        averager.accept(detector_frame(1, 0))
        averager.accept(detector_frame(2, 100))
        self.assertEqual(averager.ready.last_packet.frame_counter, 2)
        self.assertTrue(averager.ready.adc_clipped)

    def test_continuity_and_metadata_boundaries(self):
        boundaries = (
            (detector_frame(3, 200), detector_frame(4, 202)),
            (detector_frame(2, 200, exposure=16000), detector_frame(3, 202, exposure=16000)),
            (detector_frame(2, 200, profile=17), detector_frame(3, 202, profile=17)),
            (detector_frame(2, 200, count=8), detector_frame(3, 202, count=8)),
        )
        for first, second in boundaries:
            with self.subTest(frame=first):
                averager = LiveAverager(2, 12)
                averager.accept(detector_frame(1, 100))
                averager.accept(first)
                self.assertIsNone(averager.ready)
                averager.accept(second)
                np.testing.assert_array_equal(averager.ready.mean(), [201] * first.sample_count)

    def test_counter_wrap_and_timing_fault(self):
        averager = LiveAverager(2, 12)
        averager.accept(detector_frame(0xFFFFFFFF, 100))
        averager.accept(detector_frame(0, 101))
        np.testing.assert_array_equal(averager.ready.mean(), [100.5] * 4)
        averager.accept(detector_frame(1, flags=2))
        self.assertIsNone(averager.ready)
        averager.accept(detector_frame(2, 200))
        self.assertIsNone(averager.ready)
        averager.accept(detector_frame(3, 202))
        np.testing.assert_array_equal(averager.ready.mean(), [201] * 4)

    def test_display_calibration_reuses_mean_without_replacing_raw_values(self):
        device = DeviceConfig(sample_count=4, effective_start_index=0, effective_sample_count=4)
        calibration = CalibrationManager(CalibrationConfig(apply_dark_subtraction=False))
        builder = SpectrumBuilder(calibration, device)
        last = detector_frame(2, 202)
        mean = np.array([201.5, 200.0, 199.5, 190.0])
        frame = builder.build_from_frame(last, mean_adc_counts=mean, averaging=2)
        self.assertEqual(frame.adc_counts, [202] * 4)
        self.assertEqual(frame.averaging, 2)
        np.testing.assert_allclose(frame.live_display_counts, (4095 - mean) / 4095)

        calibration.update_config(calibration.config.model_copy(update={"display_normalization_mode": "auto_peak"}))
        rebuilt = builder.rebuild_live_frame(frame)
        self.assertEqual(rebuilt.adc_counts, [202] * 4)
        self.assertEqual(rebuilt.mean_adc_counts, mean.tolist())
        np.testing.assert_allclose(rebuilt.live_display_counts, (4095 - mean) / (4095 - min(mean)))


class DisplayCadenceTests(unittest.TestCase):
    def service(self, factor):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        device = DeviceConfig(sample_count=4, effective_start_index=0, effective_sample_count=4)
        config = UserConfig(device=device, ui={"live_averaging": factor})
        calibration = CalibrationConfig(apply_dark_subtraction=False)
        manager = CalibrationManager(calibration)
        state = StateManager(config, calibration)
        service = CommandService(
            state_manager=state, session_manager=SessionManager(), transport=SerialTransport(),
            calibration_manager=manager, spectrum_builder=SpectrumBuilder(manager, device),
            binary_export_dir=Path(directory.name),
        )

        def stop_worker():
            service._incoming_bytes.put_nowait(None)
            service._processor_thread.join(timeout=1)

        self.addCleanup(stop_worker)
        return service, state

    def test_independent_deadline_hits_nominal_rates(self):
        for factor, target in ((1, 30), (2, 30), (4, 30), (8, 15.625), (16, 7.8125)):
            with self.subTest(factor=factor):
                service, state = self.service(factor)
                published = []
                service.set_display_listener(lambda: published.append(state.latest_spectrum()))
                with service._stream_lock:
                    for index in range(1250):
                        now = index / 125
                        if service._averager.ready is not None and service._next_display_s <= now:
                            service._publish_display_due(service._next_display_s)
                        service._process_packet(detector_frame(index))
                        service._publish_display_due(now)
                self.assertAlmostEqual(len(published) / 10, target, delta=0.15)
                self.assertTrue(all(frame.averaging == factor for frame in published))
                self.assertEqual(len({frame.frame_id for frame in published}), len(published))

    def test_burst_coalesces_and_wavelength_preview_restores_factor(self):
        service, state = self.service(4)
        with service._stream_lock:
            for frame_id in range(12):
                service._process_packet(detector_frame(frame_id))
            self.assertIsNone(state.latest_spectrum())
            service._publish_display_due(1)
            self.assertEqual(state.latest_spectrum().frame_id, 11)

            service.set_wavelength_preview(True)
            self.assertEqual(state.get_user_config().ui.live_averaging, 4)
            service._process_packet(detector_frame(12))
            service._publish_display_due(2)
            self.assertEqual(state.latest_spectrum().averaging, 1)

            service.set_wavelength_preview(False)
            service._process_packet(detector_frame(13))
            service._publish_display_due(3)
            self.assertIsNone(state.latest_spectrum())
            for frame_id in (14, 15, 16):
                service._process_packet(detector_frame(frame_id))
            service._publish_display_due(4)
            self.assertEqual(state.latest_spectrum().averaging, 4)

    def test_changing_factor_and_reconnecting_clear_partial_groups(self):
        service, state = self.service(4)
        with service._stream_lock:
            service._process_packet(detector_frame(1, 20))
            service.set_live_averaging(2)
            service._process_packet(detector_frame(2, 40))
            service._publish_display_due(1)
            self.assertIsNone(state.latest_spectrum())
            service._reset_stream()
            service._process_packet(detector_frame(3, 60))
            service._process_packet(detector_frame(4, 80))
            service._publish_display_due(2)
            self.assertEqual(state.latest_spectrum().mean_adc_counts, [70.0] * 4)


class LogViewAndPreferenceTests(unittest.TestCase):
    def test_zoom_ticks_use_normalized_values_and_zero_breaks_the_trace(self):
        scale = LogSpectrumScale.from_preferences(3, 1)
        self.assertEqual([label for _, label in scale.ticks()], ["0.01", "0.02", "0.05", "0.1"])
        self.assertIsNone(scale.marker_fraction(0))
        self.assertAlmostEqual(scale.marker_fraction(0.01), 0.0)
        self.assertAlmostEqual(scale.marker_fraction(0.1), 1.0)
        pixels = list(range(6))
        intensities = [0.001, 0.02, 0.05, 0, 0.015, 0.2]
        first, second = scale.visible_segments(pixels, intensities)
        self.assertAlmostEqual(first[0][1], 0.0)
        self.assertEqual(first[-1][0], 2)
        self.assertEqual(second[0][0], 4)
        self.assertAlmostEqual(second[-1][1], 1.0)
        self.assertEqual(marker_value(pixels, intensities, 2), (2, 0.05))

    def test_legacy_profile_and_pin_persistence(self):
        with TemporaryDirectory() as name:
            directory = Path(name)
            default = directory / "default.json"
            default.write_text('{"ui":{"live_graph_mode":"spectrum"}}', encoding="utf-8")
            store = ConfigStore(default, directory / "user.json")
            config = store.load()
            self.assertEqual(config.ui.live_averaging, 1)
            self.assertEqual(config.ui.log_decades, 3)
            self.assertEqual(config.ui.quick_settings, [])
            config.ui.live_averaging = 16
            config.ui.live_graph_mode = "log_spectrum"
            config.ui.log_focus_decade = 2
            store.save(config)
            store.save_quick_settings(["live_averaging", "log_range"])
            restored = store.load()
            self.assertEqual(restored.ui.live_averaging, 16)
            self.assertEqual(restored.ui.log_focus_decade, 2)
            self.assertEqual(restored.ui.quick_settings, ["live_averaging", "log_range"])
