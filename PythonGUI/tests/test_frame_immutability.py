import operator
import unittest

from pydantic import ValidationError

from backend.models.frames import SpectrumFrame


class RetainedFrameTests(unittest.TestCase):
    def test_retained_frame_preserves_identity_and_sample_data_against_mutation(self):
        """R102 requires an immutable frame after publication to concurrent consumers."""
        samples = [145]
        frame = SpectrumFrame(frame_id=12, adc_counts=samples)
        samples[0] = 300
        self.assertEqual(frame.adc_counts, (145,))
        with self.subTest(field="frame_id"):
            with self.assertRaises((AttributeError, TypeError, ValidationError)):
                frame.frame_id = 13
        with self.subTest(field="adc_counts[0]"):
            with self.assertRaises((AttributeError, TypeError)):
                operator.setitem(frame.adc_counts, 0, 200)
        restored = SpectrumFrame.model_validate_json(frame.model_dump_json())
        self.assertEqual(restored, frame)
        self.assertEqual(restored.model_dump(mode="json")["adc_counts"], [145])
