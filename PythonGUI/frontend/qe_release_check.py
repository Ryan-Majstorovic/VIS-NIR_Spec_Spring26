"""Exercise the packaged component editor using the same controls as the operator."""
import csv
import json
import logging
import sys
from unittest.mock import patch

from backend.models.frames import FramePacket
from backend.storage.binary_capture import DenseFrameProcessor


def _exercise_native_picker(button, source):
    import ctypes
    from ctypes import wintypes
    import win32con
    import win32gui
    from frontend import windows_dialogs

    class NMHDR(ctypes.Structure):
        _fields_ = [("hwndFrom", wintypes.HWND), ("idFrom", ctypes.c_size_t), ("code", ctypes.c_int)]

    # Explorer-style dialogs notify their hook after the controls are initialized.
    # Drive that particular dialog on its UI thread, including on unattended desktops.
    cdn_initdone = -601
    initialized = False
    target = source.resolve() if source is not None else None
    picker_error = None
    set_timer = ctypes.windll.user32.SetTimer
    set_timer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
    set_timer.restype = ctypes.c_size_t
    hook_type = ctypes.WINFUNCTYPE(ctypes.c_size_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    @hook_type
    def on_notify(child, message, _wparam, lparam):
        nonlocal initialized, picker_error
        if message == win32con.WM_NOTIFY and NMHDR.from_address(lparam).code == cdn_initdone:
            initialized = True
            # The shell can still be loading the initial folder when this notification arrives.
            # Windows removes the child window's timer when the dialog closes.
            set_timer(child, 1, 250, None)
        elif message == win32con.WM_TIMER and _wparam == 1:
            dialog = win32gui.GetParent(child)
            command = win32con.IDCANCEL
            if target is not None:
                # The shell can reopen a remembered folder and strip the directory
                # from an initial filename. Type the absolute path into the live edit.
                edits = []

                def find_filename(hwnd, _):
                    if win32gui.GetClassName(hwnd) == "Edit" and win32gui.GetDlgCtrlID(hwnd) in (0x047C, 1001):
                        edits.append(hwnd)
                    return True

                win32gui.EnumChildWindows(dialog, find_filename, None)
                if len(edits) == 1:
                    win32gui.SendMessage(edits[0], win32con.WM_SETTEXT, 0, str(target))
                if len(edits) == 1 and win32gui.GetWindowText(edits[0]) == str(target):
                    command = win32con.IDOK
                else:
                    picker_error = f"Could not enter the absolute filename in the native dialog: {target}"
            control = win32gui.GetDlgItem(dialog, command)
            if win32gui.IsWindowEnabled(control):
                win32gui.PostMessage(control, win32con.BM_CLICK, 0, 0)
        return 0

    logging.getLogger("vis_nir_spec").info("Exercising native file dialog: %s", source or "cancel")
    choose_path = windows_dialogs._choose_path

    def choose_fixture(dialog, title, filters, flags, suggested_name="", default_extension=None):
        chosen = choose_path(dialog, title, filters, flags, suggested_name, default_extension, hook=on_notify)
        if picker_error:
            raise RuntimeError(picker_error)
        if (chosen.resolve() if chosen is not None else None) != target:
            raise RuntimeError(f"{title} returned {chosen!s}, expected {target!s}")
        return chosen

    with patch.object(windows_dialogs, "_choose_path", choose_fixture):
        button.dispatch("on_release")
    if not initialized:
        raise RuntimeError("The file button did not initialize the native dialog.")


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
        for selection in (source, None):
            _exercise_native_picker(editor.file_button, selection)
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
        if app._single_csv_button.disabled:
            raise RuntimeError("Single CSV download requires a recording despite having a complete frame.")
        _exercise_native_picker(app._single_csv_button, destination)
        with destination.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        if (len(rows) != device.sample_count or {row["frame_id"] for row in rows} != {"1"}
                or float(rows[32]["processed_adc_count"]) != 200 or float(rows[32]["wavelength_nm"]) != 500):
            raise RuntimeError("The single-spectrum CSV did not preserve the calibrated exposure.")
    result = dict(source=saved.optical_components[0].source, wavelengths_nm=wavelengths.tolist(),
                  live_gain=(intensity / volts).tolist(), recorded_counts=record.processed_adc_count[indices].tolist())
    (directory / "qe-import-result.json").write_text(json.dumps(result), encoding="utf-8")
