import unittest

import numpy as np

from backend.models.config import CalibrationConfig, DeviceConfig, OpticalComponent, PixelMappingPoint, SaturationReference
from backend.models.frames import FramePacket
from backend.processing.calibration_manager import CalibrationManager, MIN_NORMALIZED_QE_RESPONSE
from backend.processing.optical_response import detect_layout, import_component, interpolate, pixel_response
from backend.processing.spectrum_builder import SpectrumBuilder
from backend.storage.binary_capture import DenseFrameProcessor


class OpticalCsvTests(unittest.TestCase):
    def load_curve(self, text, **kwargs):
        delimiter, header = detect_layout(text)
        options = dict(name="Grating", source="grating.csv", delimiter=delimiter, header_row=header,
                       wavelength_column=0, response_column=1, unit="nm", scale="Relative")
        return import_component(text, **(options | kwargs))

    def test_vendor_preamble_reordered_columns_units_and_quoted_separator(self):
        text = ('Vendor calibration\n"note;batch";Efficiency;Wavelength (µm)\n'
                'A;80%;0.505\nB;40%;0.500\nC;42%;0.5101')
        self.assertEqual(detect_layout(text), (";", 2))
        c = self.load_curve(text, wavelength_column=2, response_column=1, unit="µm", scale="Percent")
        np.testing.assert_allclose(c.points, [(500, .4), (505, .8), (510.1, .42)])
        self.assertEqual(len(c.gaps), 1)
        np.testing.assert_allclose(c.gaps, [[505, 510.1]])

    def test_headerless_tab_file_and_strict_gap_boundary_across_full_curve(self):
        c = self.load_curve("300\t.2\n305\t.3\n310.001\t.4\n700\t.6\n705\t.4")
        self.assertEqual(c.gaps, [(305, 310.001), (310.001, 700)])

    def test_invalid_curve_rejected(self):
        for body in ("500,0.8", "500,0.8\n500,0.7", "500,nan\n550,.8", "500,-1\n550,.8",
                     "0,.5\n550,.3", "500,.8\n550", '500,.3\n550,"unterminated'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.load_curve("Wavelength,Response\n"+body)


class PixelFactorTests(unittest.TestCase):
    def setUp(self):
        self.grating = OpticalComponent(name="Grating", points=[(500, .4), (505, .8), (510, .4)])
        self.probe = OpticalComponent(name="Probe", points=[(495, .2), (505, .6)])
        self.config = CalibrationConfig(
            apply_quantum_efficiency_correction=True,
            wavelength_coefficients=[500, 2.5],
            pixel_mapping_points=[PixelMappingPoint(pixel_index=0, wavelength_nm=500),
                                  PixelMappingPoint(pixel_index=2, wavelength_nm=505)],
            optical_components=[self.grating, self.probe],
            quantum_efficiency_normalization_wavelength_nm=505,
        )

    def test_shape_preserving_turning_point_knots_linear_fallback_and_endpoints(self):
        w = np.array([499, 500, 502.5, 505, 507.5, 510, 511])
        np.testing.assert_allclose(interpolate(self.grating, w), [np.nan, .4, .7, .8, .7, .4, np.nan])
        np.testing.assert_allclose(interpolate(self.probe, w), [.36, .4, .5, .6, np.nan, np.nan, np.nan])
        irregular = OpticalComponent(name="Uneven", points=[(400,.1),(401,.4),(415,.4),(419,.6)])
        values = interpolate(irregular, np.linspace(400, 419, 501))
        self.assertTrue(np.all(np.diff(values) >= -1e-14))
        self.assertAlmostEqual(interpolate(irregular, np.array([408]))[0], .4)

    def test_preview_live_and_recording_use_same_joint_response_at_actual_pixels(self):
        expected = [.48/.16, .48/.35, 1, 1]
        device = DeviceConfig()
        config = CalibrationConfig.model_validate_json(self.config.model_dump_json())
        manager = CalibrationManager(config)
        w, volts, intensity = manager.apply(range(4), [50]*4, device)
        response = pixel_response(config, w, MIN_NORMALIZED_QE_RESPONSE)
        np.testing.assert_allclose(response.factors, expected)
        np.testing.assert_allclose(response.relative[:3], [.16/.48, .35/.48, 1])
        self.assertEqual(response.covered.tolist(), [True, True, True, False])
        self.assertTrue(np.isnan(response.relative[3]))
        np.testing.assert_allclose(intensity / volts, expected)
        np.testing.assert_allclose(DenseFrameProcessor(device, config).static_data.qe_correction[:4], expected)
        config.apply_dark_subtraction = False
        config.display_normalization_mode = "auto_peak"
        frame = FramePacket(frame_counter=1, sample_count=4, effective_start=0, effective_count=4,
                            flags=0, adc_counts=[3000]*4)
        live = SpectrumBuilder(manager, device).build_from_frame(frame)
        np.testing.assert_allclose(live.live_display_counts, np.array(expected)/max(expected))

    def test_disabled_component_master_map_and_missing_fit(self):
        manager = CalibrationManager(self.config)
        self.config.optical_components[1].enabled = False
        np.testing.assert_allclose(1/manager.build_quantum_efficiency_curve([500, 505]), [2,1])
        for field, value in (("apply_wavelength_mapping", False), ("apply_quantum_efficiency_correction", False),
                             ("pixel_mapping_points", []), ("quantum_efficiency_normalization_wavelength_nm", 600)):
            with self.subTest(field=field):
                original = getattr(self.config, field)
                setattr(self.config, field, value)
                np.testing.assert_equal(manager.build_quantum_efficiency_curve([500, 505]), [1,1])
                setattr(self.config, field, original)

    def test_absolute_efficiencies_multiply_independently_of_reference(self):
        common = dict(name="Optic", source="eff.csv", delimiter=",", header_row=0,
                      wavelength_column=0, response_column=1, unit="nm")
        self.config.optical_components = [
            import_component("500,50\n505,50", scale="Percent", **common),
            import_component("500,.8\n505,.8", scale="Fraction", **common),
        ]
        self.config.quantum_efficiency_normalization_wavelength_nm = 900
        restored = CalibrationConfig.model_validate_json(self.config.model_dump_json())
        manager = CalibrationManager(restored)
        _, volts, intensity = manager.apply(range(3), [100]*3, DeviceConfig())
        np.testing.assert_allclose(intensity / volts, [2.5]*3)
        np.testing.assert_allclose(DenseFrameProcessor(DeviceConfig(), restored).static_data.qe_correction[:3], [2.5]*3)
        restored.optical_components.append(OpticalComponent(name="Relative", reference_nm=505,
                                                            points=[(500,.4), (505,.8)]))
        np.testing.assert_allclose(1/manager.build_quantum_efficiency_curve([500,505]), [5,2.5])

    def test_measured_zero_and_small_positive_response_respect_instrument_gain_cap(self):
        self.config.optical_components = [OpticalComponent(name="Filter", points=[(500,0), (502,.0001), (505,1)])]
        response = pixel_response(self.config, [500, 502, 505], MIN_NORMALIZED_QE_RESPONSE)
        np.testing.assert_allclose(response.factors, [1000, 1000, 1])
        np.testing.assert_allclose(response.relative, [0, .0001, 1])

    def test_qe_gain_cannot_trigger_or_hide_the_raw_near_saturation_warning(self):
        device = DeviceConfig(sample_count=6, effective_start_index=1, effective_sample_count=4,
                              trailing_dummy_count=1)
        config = self.config
        config.apply_dark_subtraction = False
        config.saturation_reference = SaturationReference(
            raw_counts=[1800]*6, dark_baseline=[3400]*6, timing_profile_id=7,
            effective_start_index=1, effective_sample_count=4, adc_resolution_bits=12, frame_count=8,
        )
        config.optical_components = [OpticalComponent(name="Grating", scale="Percent",
                                                      points=[(500, .0001), (505, .0001), (512.5, .8)])]
        manager = CalibrationManager(config)
        builder = SpectrumBuilder(manager, device)
        # At the 87.5% boundary this inverted detector reads exactly 2000 ADC.
        for counts, expected in (([2500, 2001, 2001, 2001, 2500, 2500], False),
                                 ([2000, 2000, 2000, 2001, 2500, 2500], False),
                                 ([2500, 2000, 2000, 2000, 2500, 2500], True)):
            with self.subTest(counts=counts):
                packet = FramePacket(frame_counter=1, sample_count=6, effective_start=1, effective_count=4,
                                     flags=0, timing_profile_id=7, adc_counts=counts)
                off = config.model_copy(update={"apply_quantum_efficiency_correction": False})
                manager.update_config(off)
                original = builder.build_from_frame(packet)
                self.assertEqual(original.near_saturation, expected)
                manager.update_config(config)
                enabled = builder.build_from_frame(packet)
                self.assertEqual(enabled.near_saturation, expected)
                self.assertEqual(builder.rebuild_live_frame(original).near_saturation, expected)
                np.testing.assert_allclose(enabled.live_display_counts[1:5], original.live_display_counts[1:5])
                manager.update_config(off)
                self.assertEqual(builder.rebuild_live_frame(enabled).near_saturation, expected)

                # The recorder applies the gain to corrected counts while its
                # raw ADC and absolute saturation fraction retain their values.
                raw = DenseFrameProcessor(device, off).build_record(packet)
                corrected = DenseFrameProcessor(device, config).build_record(packet)
                self.assertAlmostEqual(corrected.processed_adc_count[1]/raw.processed_adc_count[1], 1000)
                np.testing.assert_array_equal(corrected.raw_adc_count, raw.raw_adc_count)
                np.testing.assert_allclose(corrected.processed_intensity, raw.processed_intensity)
