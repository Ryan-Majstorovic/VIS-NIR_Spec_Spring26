"""Exercise the packaged component editor using the same controls as the operator."""
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from backend.models.frames import FramePacket
from backend.storage.binary_capture import DenseFrameProcessor


def _answer_native_picker(thread_id, source, title="Open component response file"):
    import win32con
    import win32gui

    def find_dialog(hwnd, matches):
        if (win32gui.GetClassName(hwnd) == "#32770"
                and win32gui.GetWindowText(hwnd) == title
                and win32gui.IsWindowVisible(hwnd)):
            matches.append(hwnd)
        return True

    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        matches = []
        win32gui.EnumThreadWindows(thread_id, find_dialog, matches)
        if matches:
            dialog = matches[0]
            if source is None:
                win32gui.PostMessage(dialog, win32con.WM_COMMAND, win32con.IDCANCEL, 0)
                return
            edits = []
            def find_filename(hwnd, _):
                # Filename edit in the Explorer-style and modern shell dialogs.
                if win32gui.GetClassName(hwnd) == "Edit" and win32gui.GetDlgCtrlID(hwnd) in (0x047C, 1001):
                    edits.append(hwnd)
                return True
            win32gui.EnumChildWindows(dialog, find_filename, None)
            if edits:
                win32gui.SendMessage(edits[0], win32con.WM_SETTEXT, 0, str(source.resolve()))
                win32gui.PostMessage(dialog, win32con.WM_COMMAND, win32con.IDOK, 0)
                return
        time.sleep(.05)
    raise RuntimeError("The Windows Open dialog did not expose its filename field.")


def exercise_component_import(app, directory):
    app.pixel_mapping_input.text = "32, 500\n42, 525"
    app.wavelength_fit_order_input.text = "1"
    fit = app.fit_wavelength_coefficients_from_points()
    if not fit.ok:
        raise RuntimeError(fit.message)
    app._set_correction_enabled("apply_wavelength_mapping", True)
    app._set_correction_enabled("apply_dark_subtraction", False)
    app.save_calibration()
    app._set_correction_enabled("apply_quantum_efficiency_correction", True)
    panel = app.optical_panel
    panel.add_button.dispatch("on_release")
    editor = panel.editor_host.children[0]
    sample_folder = directory / "sample curves"
    sample_folder.mkdir(exist_ok=True)
    source = sample_folder / "release-grating.csv"
    source.write_text("Wavelength,Efficiency\n500,50\n505,25\n", encoding="utf-8")
    if sys.platform == "win32":
        import win32api

        with ThreadPoolExecutor(max_workers=1) as worker:
            for selection in (source, None):
                reply = worker.submit(_answer_native_picker, win32api.GetCurrentThreadId(), selection)
                editor.file_button.dispatch("on_release")
                reply.result()
                if editor.source != source.name:
                    raise RuntimeError("The native picker failed to load or retain the selected CSV.")
    else:
        editor.load_file(source)
    editor.guess_layout()
    editor.scale.text = "Percent"
    editor.apply()
    if panel.editor_host.children:
        raise RuntimeError(f"Component CSV import failed: {editor.status.text}")
    from backend.core.runtime import build_runtime

    runtime = app.runtime
    # Restart from the saved profile before any global save can mask a lost QE edit.
    reopened = build_runtime(runtime.paths)
    saved = reopened.state_manager.get_calibration_config()
    if saved != runtime.state_manager.get_calibration_config():
        raise RuntimeError("The reopened profile differs from the applied QE calibration.")
    device = runtime.state_manager.get_user_config().device
    indices = [32, 33, 34]
    wavelengths, volts, intensity = runtime.calibration_manager.apply(indices, [100] * 3, device)
    # A 12-bit inverted detector reading of 3995 corresponds to 100 light counts.
    packet = FramePacket(frame_counter=1, flags=1, sample_count=device.sample_count,
                         effective_start=device.effective_start_index, effective_count=device.effective_sample_count,
                         adc_counts=[3995] * device.sample_count)
    record = DenseFrameProcessor(device, saved).build_record(packet)
    if sys.platform == "win32":
        runtime.state_manager.set_last_spectrum(runtime.spectrum_builder.build_from_frame(packet))
        app.refresh_status()
        destination = directory / "single spectrum.csv"
        with ThreadPoolExecutor(max_workers=1) as worker:
            reply = worker.submit(_answer_native_picker, win32api.GetCurrentThreadId(), destination, "Download Single CSV")
            if app._single_csv_button.disabled:
                raise RuntimeError("Single CSV download requires a recording despite having a complete frame.")
            app._single_csv_button.dispatch("on_release")
            reply.result()
        with destination.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        if (len(rows) != device.sample_count or {row["frame_id"] for row in rows} != {"1"}
                or float(rows[32]["processed_adc_count"]) != 200 or float(rows[32]["wavelength_nm"]) != 500):
            raise RuntimeError("The single-spectrum CSV did not preserve the calibrated exposure.")
    result = dict(source=saved.optical_components[0].source, wavelengths_nm=wavelengths.tolist(),
                  live_gain=(intensity / volts).tolist(), recorded_counts=record.processed_adc_count[indices].tolist())
    (directory / "qe-import-result.json").write_text(json.dumps(result), encoding="utf-8")
