"""Exercise the packaged component editor using the same controls as the operator."""
import json

from backend.models.frames import FramePacket
from backend.storage.binary_capture import DenseFrameProcessor


def exercise_component_import(app, directory):
    app.pixel_mapping_input.text = "32, 500\n42, 525"
    app.wavelength_fit_order_input.text = "1"
    fit = app.fit_wavelength_coefficients_from_points()
    if not fit.ok:
        raise RuntimeError(fit.message)
    app._set_correction_enabled("apply_wavelength_mapping", True)
    app._set_correction_enabled("apply_quantum_efficiency_correction", True)
    app._set_correction_enabled("apply_dark_subtraction", False)
    panel = app.optical_panel
    panel.add_button.dispatch("on_release")
    editor = panel.editor_host.children[0]
    source = directory / "release-grating.csv"
    source.write_text("Wavelength,Efficiency\n500,50\n505,25\n", encoding="utf-8")
    editor.load_file(source)
    editor.guess_layout()
    editor.scale.text = "Percent"
    editor.apply()
    if panel.editor_host.children:
        raise RuntimeError(f"Component CSV import failed: {editor.status.text}")
    app.save_calibration()
    runtime = app.runtime
    saved = runtime.calibration_store.load()
    device = runtime.state_manager.get_user_config().device
    indices = [32, 33, 34]
    wavelengths, volts, intensity = runtime.calibration_manager.apply(indices, [100] * 3, device)
    # A 12-bit inverted detector reading of 3995 corresponds to 100 light counts.
    packet = FramePacket(frame_counter=1, flags=1, sample_count=device.sample_count,
                         effective_start=device.effective_start_index, effective_count=device.effective_sample_count,
                         adc_counts=[3995] * device.sample_count)
    record = DenseFrameProcessor(device, saved).build_record(packet)
    result = dict(source=saved.optical_components[0].source, wavelengths_nm=wavelengths.tolist(),
                  live_gain=(intensity / volts).tolist(), recorded_counts=record.processed_adc_count[indices].tolist())
    (directory / "qe-import-result.json").write_text(json.dumps(result), encoding="utf-8")
