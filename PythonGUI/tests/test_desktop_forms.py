"""Exercise the desktop forms and plot updates with a hidden Kivy window."""
import csv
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
                                  calibration_store=CalibrationStore(Path(__file__).resolve().parents[1] / "configs/default_calibration.json",
                                                                     folder / "cal.json"))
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

    def test_guided_calibration_zoom_preserves_detector_pixels(self):
        from frontend.kivy_app import CalibrationDialog

        app = self.app
        app.runtime.calibration_store.save(CalibrationConfig())
        app.wavelength_fit_order_input.text = "1"
        dialog = CalibrationDialog("Pixel to wavelength", height=650, body_min_height=270)
        app._show_guided_wavelength_capture(dialog, [532, 650], [])
        self.addCleanup(dialog.dispatch, "on_dismiss")
        plot = app.calibration_plot
        axis = app.calibration_plot_x_axis
        controls = {w.text: w for w in dialog.body.walk(restrict=True) if hasattr(w, "text")}
        zoom_in, zoom_out, reset = (controls[text] for text in ("Zoom in", "Zoom out", "Full range"))
        capture = controls["Capture 532 nm Peak"]
        self.assertTrue(zoom_in.disabled)
        frame = SpectrumFrame(frame_id=1, effective_start_index=32, effective_sample_count=64,
                              live_display_counts=(0.25,) * 96)
        app._refresh_calibration_plot(frame)
        plot._select_cursor(48)
        self.assertFalse(zoom_in.disabled)
        zoom_in.dispatch("on_release")
        low, high = plot.visible_pixel_range
        self.assertEqual(high - low + 1, 32)
        self.assertEqual((axis._labels[0], axis._labels[-1]), (str(low), str(high)))
        app._refresh_calibration_plot(frame.model_copy(update={"frame_id": 2, "live_display_counts": (0.75,) * 96}))
        self.assertEqual(plot.visible_pixel_range, (low, high))
        self.assertEqual(plot.current_cursor_value(), (80, 0.75))
        plot.reverse_horizontal_axis = True
        plot.keyboard_on_key_down(None, (0, "right"), "", [])
        self.assertEqual(plot.current_cursor_value()[0], 79)
        for _ in range(4):
            zoom_in.dispatch("on_release")
        self.assertTrue(zoom_in.disabled)
        self.assertEqual(len(axis._labels), 2)
        app._apply_plot_display_mode(axis_font_sp=14)
        self.assertEqual(plot._x_grid_count, 2)
        zoom_out.dispatch("on_release")
        self.assertEqual(len(plot._x_values), 4)
        reset.dispatch("on_release")
        self.assertEqual(plot.visible_pixel_range, (32, 95))
        self.assertTrue(reset.disabled)

        # Deliver a wheel event through the scroll view that contains the plot.
        plot.size = (600, 180)
        left, bottom, width, height = plot._plot_bounds
        scroll = dialog._body_scroll
        scroll.size = (640, 300)
        pos = scroll.to_parent(left + width, bottom + height / 2)
        self.assertTrue(scroll.dispatch("on_touch_down", SimpleNamespace(pos=pos, button="scrollup")))
        self.assertEqual(plot.visible_pixel_range, (32, 63))
        self.assertTrue(capture.disabled)
        plot._select_cursor(8)
        capture.dispatch("on_release")
        self.assertEqual(plot.visible_pixel_range, (32, 95))
        self.assertIsNone(plot.current_cursor_value())
        plot._select_cursor(48)
        zoom_in.dispatch("on_release")
        capture.dispatch("on_release")
        dialog.primary.dispatch("on_release")
        points = app.runtime.calibration_store.load().pixel_mapping_points
        self.assertEqual([(p.pixel_index, p.wavelength_nm) for p in points], [(40, 532), (80, 650)])

    def test_single_csv_pins_exposure_before_save_and_uses_paused_trace(self):
        app = self.app
        state = app.runtime.state_manager
        device = state.get_user_config().device
        counts = (3995,) * device.sample_count
        frame = SpectrumFrame(frame_id=12, timestamp_ns=1700000000000000001, adc_counts=counts)
        newer = frame.model_copy(update={"frame_id": 13})
        self.assertTrue(app._single_csv_button.disabled)
        state.set_last_spectrum(frame)
        app.refresh_status()
        self.assertFalse(app._single_csv_button.disabled)
        with TemporaryDirectory() as folder, patch("frontend.kivy_app.sys.platform", "win32"):
            output = Path(folder) / "single exposure.csv"

            def choose(_name):
                state.set_last_spectrum(newer)
                return output

            with patch("frontend.kivy_app.choose_spectrum_csv_path", side_effect=choose):
                app._single_csv_button.dispatch("on_release")
            with output.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), device.sample_count)
            self.assertEqual({row["frame_id"] for row in rows}, {"12"})
            self.assertEqual(rows[32]["timestamp_ns"], str(frame.timestamp_ns))
            self.assertEqual((rows[32]["raw_adc_count"], rows[32]["wavelength_nm"]), ("3995", ""))
            self.assertEqual(sum(int(row["active_pixel"]) for row in rows), device.effective_sample_count)
            self.enable_optical_map()
            app._render_plot(frame)
            app.toggle_live_display()
            state.set_last_spectrum(newer)
            with patch("frontend.kivy_app.choose_spectrum_csv_path", return_value=output):
                app.download_single_csv()
            with output.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(rows[32]["frame_id"], "12")
            self.assertAlmostEqual(float(rows[32]["wavelength_nm"]), 500)
            with patch("frontend.kivy_app.choose_spectrum_csv_path", return_value=None), \
                    patch("frontend.kivy_app.write_single_spectrum_csv") as writer:
                app.download_single_csv()
                writer.assert_not_called()
            self.assertFalse(state.snapshot(include_spectrum=False).recording.active)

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

    def test_reopen_edit_and_preview_saved_csv_without_source_file(self):
        from backend.models.config import OpticalComponent
        self.enable_optical_map()
        self.app.save_calibration()  # Save the manually fitted wavelength map before importing a curve.
        panel = self.app.optical_panel
        panel.open_import(None)
        editor = panel.editor_host.children[0]
        raw = "Calibration scan\nWavelength;Channel A;Channel B\n0.4;0.5;0.8\n0.55;0.6;1\n1.1;0.2;0"
        with TemporaryDirectory() as folder:
            path = Path(folder) / "ccd.csv"
            path.write_text(raw)
            editor.load_file(path)
        editor.guess_layout()
        editor.unit.text = "µm"
        editor.response.text = editor.response.values[2]
        editor.apply()
        saved = self.app.runtime.calibration_store.load()
        self.app.runtime.state_manager.set_calibration_config(saved)
        panel.open_import(0)
        editor = panel.editor_host.children[0]
        self.assertEqual((editor.raw.text, editor.unit.text, editor.response.text),
                         (raw, "µm", "3. Channel B"))
        self.assertEqual(editor.plot.component.points[0], (400, .008))
        editor.scale.text = "Relative"
        editor.reference.text = "550"
        editor.raw.text = raw.replace("0.55;0.6;1", "0.55;0.6;0.95")
        editor.preview()
        self.assertEqual(editor.plot.component.points, ((400, .8), (550, .95), (1100, 0)))
        editor.apply()
        self.assertEqual(len(panel.config().optical_components), 1)
        changed = self.app.runtime.calibration_store.load().optical_components[0]
        self.assertEqual((changed.source, changed.reference_nm, changed.scale), ("ccd.csv", 550, "Relative"))
        self.assertEqual(changed.points[1], (550, .95))

        legacy = OpticalComponent(name="Legacy CCD", scale="Percent", source="old.csv",
                                  points=[(400, .008), (550, .01)])
        panel.replace(0, legacy)
        panel.open_import(0)
        editor = panel.editor_host.children[0]
        editor.scale.text = "Relative"
        editor.preview()
        self.assertEqual(editor.plot.component.points, ((400, .8), (550, 1)))
        editor.raw.text = "invalid"
        editor.preview()
        self.assertIsNone(editor.plot.component)
        editor.dismiss()
        self.assertEqual(panel.config().optical_components[0], legacy)

    def test_qe_survives_a_packaged_update_alongside_previous_calibrations(self):
        import sys
        from backend.core.runtime import build_runtime, resolve_runtime_paths

        bundle = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as folder, patch.dict(os.environ, {"LOCALAPPDATA": folder}), \
                patch.object(sys, "frozen", True, create=True), patch.object(sys, "_MEIPASS", bundle, create=True):
            def launch(version):
                exe = Path(folder) / version / "app" / "VISNIRSpectrometer.exe"
                with patch.object(sys, "executable", str(exe)):
                    return build_runtime(resolve_runtime_paths(bundle))

            first = launch("old")
            reference = dict(raw_counts=[3200], dark_baseline=[10], effective_start_index=0,
                             effective_sample_count=1, adc_resolution_bits=12, frame_count=8, timing_profile_id=1)
            before = CalibrationConfig.model_validate(dict(
                pixel_mapping_points=[dict(pixel_index=32, wavelength_nm=500), dict(pixel_index=42, wavelength_nm=525)],
                wavelength_coefficients=[420, 2.5], wavelength_fit_order=1,
                bias_counts=[10], dark_offset_counts=[2], intensity_correction=[.7],
                saturation_reference=reference, saturation_plot_reference=dict(reference, plateau_adc=3180),
                quantum_efficiency_points=[dict(wavelength_nm=550, relative_value=.8)],
                optical_components=[dict(name="Older CCD", source="ccd.csv", points=[[500, .8], [505, .6]])],
            ))
            first.calibration_store.save(before)
            app = self.app_class(launch("intermediate"))
            app.build()
            app.flat_field_input.text = "0.03"
            app._set_correction_enabled("apply_quantum_efficiency_correction", True)
            panel = app.optical_panel
            panel.open_import(None)
            editor = panel.editor_host.children[0]
            source = Path(folder) / "grating.csv"
            source.write_text("Wavelength,Efficiency\n500,80\n505,40")
            editor.load_file(source)
            editor.apply()
            self.assertFalse(panel.editor_host.children)
            source.unlink()
            panel.toggle(0, False)
            expected = before.model_copy(deep=True)
            expected.apply_quantum_efficiency_correction = True
            expected.optical_components[0].enabled = False
            grating = panel.config().optical_components[1]
            self.assertEqual(grating.points, ((500, .8), (505, .4)))
            self.assertEqual(grating.source, "grating.csv")
            self.assertIsNotNone(grating.csv_input)
            expected.optical_components.append(grating)

            updated = self.app_class(launch("new"))
            updated.build()
            self.assertEqual(updated.runtime.state_manager.get_calibration_config(), expected)
            self.assertTrue(updated._calibration_switches["apply_quantum_efficiency_correction"].active)
            updated.optical_panel.open_import(1)
            reopened = updated.optical_panel.editor_host.children[0]
            self.assertEqual(reopened.raw.text, grating.csv_input.text)
            self.assertEqual(reopened.plot.component.points, grating.points)
            reopened.dismiss()
            updated.optical_panel.remove(1)
            updated._set_correction_enabled("apply_quantum_efficiency_correction", False)
            expected.optical_components.pop()
            expected.apply_quantum_efficiency_correction = False
            self.assertEqual(launch("newer").state_manager.get_calibration_config(), expected)

    def test_failed_qe_save_keeps_previous_calibration_and_allows_retry(self):
        self.enable_optical_map()
        app = self.app
        store = app.runtime.calibration_store
        before = store.load()
        panel = app.optical_panel
        panel.open_import(None)
        editor = panel.editor_host.children[0]
        editor.name.text = "CCD"
        editor.raw.text = "nm,QE\n500,40\n505,80"
        with patch.object(store, "save", side_effect=OSError("disk full")):
            editor.apply()
            self.assertIn(editor, panel.editor_host.children)
            self.assertIn("Could not save", editor.status.text)
            self.assertEqual(panel.config().optical_components, [])
            app._set_correction_enabled("apply_quantum_efficiency_correction", False)
            self.assertTrue(app._calibration_switches["apply_quantum_efficiency_correction"].active)
        self.assertEqual(store.load(), before)
        editor.apply()
        self.assertEqual(store.load().optical_components[0].name, "CCD")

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
