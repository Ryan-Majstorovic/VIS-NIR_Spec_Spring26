"""Exercise the desktop forms and plot updates with a hidden Kivy window."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from backend.core.performance_monitor import PerformanceMonitor
from backend.core.session_manager import SessionManager
from backend.core.state_manager import StateManager
from backend.models.config import CalibrationConfig, UserConfig
from backend.models.frames import SpectrumFrame
from backend.models.status import RecordingStatus
from backend.processing.calibration_manager import CalibrationManager
from backend.storage.calibration_store import CalibrationStore
from backend.storage.config_store import ConfigStore


class DesktopFormTests(unittest.TestCase):
    requires_kivy_window = True

    @classmethod
    def setUpClass(cls):
        # Configure the test window before importing Kivy's Window singleton.
        for key, value in {"KCFG_GRAPHICS_WINDOW_STATE": "hidden", "KIVY_NO_ARGS": "1",
                           "KIVY_NO_FILELOG": "1", "KIVY_NO_CONFIG": "1"}.items():
            previous = os.environ.get(key)
            if previous is None:
                cls.addClassCleanup(os.environ.pop, key, None)
            else:
                cls.addClassCleanup(os.environ.__setitem__, key, previous)
            os.environ[key] = value
        from frontend.kivy_app import DesktopSpectrometerApp
        cls.app_class = DesktopSpectrometerApp

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        user = UserConfig()
        calibration = CalibrationConfig()
        state = StateManager(user, calibration)
        service = Mock()
        service.apply_calibration_config.side_effect = lambda config, **kwargs: state.set_calibration_config(config)
        settings = ConfigStore(folder / "default.json", folder / "user.json")
        settings.save(user)
        runtime = SimpleNamespace(state_manager=state, config_store=settings, command_service=service,
                                  session_manager=SessionManager(),
                                  calibration_manager=CalibrationManager(calibration), performance_monitor=PerformanceMonitor(),
                                  calibration_store=CalibrationStore(folder / "default-cal.json", folder / "cal.json"))
        self.app = self.app_class(runtime)
        self.app.build()

    def test_guided_bias_capture_saves_only_the_configured_recent_frames(self):
        from frontend.kivy_app import CalibrationDialog

        app = self.app
        app.runtime.calibration_store.save(CalibrationConfig())
        app.bias_capture_count_input.text = "2"
        for i, counts in enumerate(([1000, 2000], [10, 30], [16, 32])):
            app.runtime.session_manager.append_raw_frame(SpectrumFrame(
                frame_id=i, adc_counts=counts, integration_us=200, timing_profile_id=7))
        # Keep the dialog off screen and invoke its actual bound button callbacks.
        with patch.object(CalibrationDialog, "open", autospec=True) as opened:
            app.capture_bias_reference()
        dialog = opened.call_args.args[0]
        button = next(w for w in dialog.body.children if getattr(w, "text", "") == "Capture Covered Frames")
        button.dispatch("on_release")
        dialog.primary.dispatch("on_release")
        saved = app.runtime.calibration_store.load()
        self.assertEqual(saved.bias_counts, [13, 31])
        self.assertEqual((saved.bias_capture_frame_count, saved.bias_integration_us, saved.bias_timing_profile_id),
                         (2, 200, 7))

    def test_processed_and_raw_plot_views_read_the_same_immutable_frame(self):
        app = self.app
        frame = SpectrumFrame(frame_id=12, adc_counts=[100, 200], live_display_counts=[0.25, 0.5])
        app._live_display_running = True
        app.raw_adc_view = False
        app._render_plot(frame)
        self.assertEqual(tuple(app.plot._frame_values), (0.25, 0.5))
        app.raw_adc_view = True
        app._render_plot(frame)
        self.assertEqual(tuple(app.plot._frame_values), (100, 200))
        self.assertEqual(frame.live_display_counts, (0.25, 0.5))

    def test_each_calibration_switch_shares_a_card_with_its_reference(self):
        for field, editor in (("apply_dark_subtraction", self.app.bias_vector_input),
                              ("apply_intensity_correction", self.app.flat_field_input),
                              ("apply_quantum_efficiency_correction", self.app.optical_panel),
                              ("apply_wavelength_mapping", self.app.pixel_mapping_input)):
            with self.subTest(field=field):
                self.assertIn(self.app._calibration_switches[field], list(editor.parent.walk(restrict=True)))

    def enable_optical_map(self):
        app = self.app
        app.pixel_mapping_input.text = "32, 500\n42, 525"
        app.wavelength_fit_order_input.text = "1"
        self.assertTrue(app.fit_wavelength_coefficients_from_points().ok)
        app._set_correction_enabled("apply_wavelength_mapping", True)
        app._set_correction_enabled("apply_quantum_efficiency_correction", True)

    def test_component_import_preview_pixel_table_jump_and_persist(self):
        app = self.app
        panel = app.optical_panel
        self.assertTrue(panel.add_button.disabled)
        self.enable_optical_map()
        panel.add_button.dispatch("on_release")
        dialog = panel.editor_host.children[0]
        self.assertIsNone(dialog.reference_row.parent)
        dialog.name.text = "Grating"
        with TemporaryDirectory() as folder:
            source = Path(folder) / "grating.csv"
            source.write_text("serial 18\nEfficiency;Wavelength\n40;500\n80;505\n40;510\n20;530", encoding="utf-8-sig")
            dialog.load_file(source)
        dialog.guess_layout()
        dialog.scale.text = "Percent"
        dialog.preview()
        self.assertEqual(dialog.gap_list.text, "510–530 nm (20 nm gap)")
        dialog.apply()
        self.assertEqual(panel.table.data[1]["values"], ("33", "502.50", "0.7", "1.4286 ×"))
        self.assertFalse(panel.editor_host.children)
        self.assertEqual(panel.table.data[-1]["values"][3], "Outside coverage")
        panel.jump.text = "3679"
        panel.go()
        self.assertTrue(panel.table.data[-1]["selected"])
        app.save_calibration()
        saved = app.runtime.calibration_store.load()
        self.assertEqual(saved.optical_components[0].source, "grating.csv")
        self.assertEqual(saved.optical_components[0].points[0], (500, .4))
        self.assertEqual(saved.optical_components[0].gaps, [(510, 530)])
        app._set_correction_enabled("apply_wavelength_mapping", False)
        self.assertTrue(panel.add_button.disabled)
        self.assertEqual(panel.table.data[1]["values"][1:], ("—", "—", "—"))

    def test_probe_swap_cancel_and_invalid_replacement(self):
        from backend.models.config import OpticalComponent

        self.enable_optical_map()
        panel = self.app.optical_panel
        for name in ("A", "B"):
            panel.replace(None, OpticalComponent(name=name, probe=True, points=[(500, .2), (505, .4)]))
        self.assertEqual([c.enabled for c in panel.config().optical_components], [False, True])
        panel.toggle(0, True)
        before = panel.config()
        self.assertEqual([c.enabled for c in before.optical_components], [True, False])
        panel.open_import(0)
        dialog = panel.editor_host.children[0]
        dialog.raw.text = "wavelength,efficiency\n500,0.4\n500,0.9"
        dialog.apply()
        self.assertEqual(panel.config(), before)
        dialog.dismiss()
        self.assertEqual(panel.config(), before)

    def test_save_rejects_nonfinite_input_then_persists_valid_manual_corrections(self):
        self.app.flat_field_input.text = "1, nan"
        self.app.save_calibration()
        self.app.runtime.command_service.apply_calibration_config.assert_not_called()
        self.app.flat_field_input.text = "0.5, 2"
        self.app.qe_points_input.text = "500, 1\n550, 0.5"
        self.app.save_calibration()
        saved = self.app.runtime.calibration_store.load()
        self.assertEqual(saved.intensity_correction, [0.5, 2])
        self.assertEqual([(p.wavelength_nm, p.relative_value) for p in saved.quantum_efficiency_points],
                         [(500, 1), (550, 0.5)])
        self.assertEqual(self.app.runtime.state_manager.get_calibration_config(), saved)

    def test_changed_reference_points_require_refit_before_saving_wavelength_axis(self):
        app = self.app
        config = app.runtime.state_manager.get_calibration_config()
        self.assertEqual(app._format_plot_axis_label(35, config), "35")
        app.pixel_mapping_input.text = "32, 500\n42, 520"
        app.wavelength_fit_order_input.text = "1"
        app.save_calibration()
        app.runtime.command_service.apply_calibration_config.assert_not_called()
        self.assertTrue(app.fit_wavelength_coefficients_from_points().ok)
        app.save_calibration()
        saved = app.runtime.calibration_store.load()
        self.assertIn("degree 1, 2 reference points", app._wavelength_fit_status(saved))
        saved.apply_wavelength_mapping = True
        self.assertEqual(app._format_plot_axis_label(35, saved), "506")
        saved.apply_wavelength_mapping = False
        self.assertEqual(app._format_plot_axis_label(35, saved), "35")

    def test_recording_card_visibility_labels_and_export_interlock(self):
        app = self.app
        config = app.runtime.state_manager.get_user_config()
        for visible in (False, True):
            config.ui.show_command_card = visible
            app.runtime.state_manager.set_user_config(config)
            self.assertEqual(app._command_card in app._visible_side_panel_cards(), visible)
        for active, exporting, label in ((False, False, "Start Binary Recording"),
                                        (True, False, "Stop Binary Recording"),
                                        (False, True, "Start Binary Recording")):
            app.runtime.state_manager.set_recording_status(RecordingStatus(active=active, exporting=exporting))
            app.refresh_status()
            self.assertEqual(app._recording_button.text, label)
            self.assertEqual(app._recording_button.disabled, exporting)


    def test_incremental_waterfall_reuses_texture_and_shifts_retained_row(self):
        plot = self.app.spectrogram_plot
        dark, middle, bright = [0] * 256, [0.5] * 256, [1] * 256
        plot.set_frame_history([dark, middle], frame_ids=[10, 11])
        texture, buffer = plot._texture, plot._texture_buffer
        self.assertIsNotNone(texture)
        stride = 256 * 4
        old_last_row = bytes(buffer[stride:])
        plot.set_frame_history([middle, bright], frame_ids=[11, 12])
        self.assertIs(plot._texture, texture)
        self.assertIs(plot._texture_buffer, buffer)
        self.assertEqual(bytes(buffer[:stride]), old_last_row)
        self.assertNotEqual(bytes(buffer[stride:]), old_last_row)
        self.assertEqual(plot._row_frame_ids, [11, 12])

    def test_reverse_axis_mirrors_spectrum_and_waterfall_and_persists(self):
        app = self.app
        app.plot._x_values = [32, 132]
        for enabled, transform in ((True, (110, -1)), (False, (10, 1))):
            app._set_horizontal_axis_reversed(enabled)
            self.assertEqual(app.plot._horizontal_transform(10, 100), transform)
            self.assertEqual(app.spectrogram_plot.reverse_horizontal_axis, enabled)
            self.assertEqual(app.runtime.config_store.load().ui.reverse_horizontal_axis, enabled)
