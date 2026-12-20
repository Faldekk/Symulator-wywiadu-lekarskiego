import unittest
from backend.conversation.grounding import unsupported_details


class GroundingTests(unittest.TestCase):
    def test_invented_time_is_rejected(self):
        self.assertIn("unsupported_quantity", unsupported_details("Od trzech dni.", {"symptoms": {"onset": "Od miesiąca"}}, []))
        self.assertEqual(unsupported_details("Od trzech dni.", {"symptoms": {"onset": "Trzy dni temu"}}, []), [])

    def test_doctor_information_is_allowed_but_old_model_is_not_source(self):
        self.assertEqual(unsupported_details("Od dwóch dni.", {}, [{"role": "user", "content": "Mówił pan o dwóch dniach."}]), [])
        self.assertIn("unsupported_quantity", unsupported_details("Od dwóch dni.", {}, [{"role": "assistant", "content": "Od dwóch dni."}]))

    def test_unknown_medication_is_not_a_denial(self):
        self.assertIn("unsupported_medication_denial", unsupported_details("Nie przyjmuję żadnych leków.", {}, []))
        self.assertEqual(unsupported_details("Nie przyjmuję żadnych leków.", {"background": "Nie przyjmuje leków"}, []), [])

    def test_missing_medication_data_does_not_invent_denial(self):
        from backend.ai import patient
        from unittest.mock import patch
        with patch.object(patient, "urlopen") as generate:
            turn = patient.reply([{"role": "user", "content": "Jakie leki pan lub pani przyjmuje?"}], patient.CASES["1"], "normal", 50, "female")
        generate.assert_not_called()
        self.assertIn("dokumentacji", turn.reply)
        self.assertNotIn("Nie przyjmuję", turn.reply)

    def test_known_medication_is_kept(self):
        from backend.ai.patient import CASES
        from backend.conversation.grounding import medication_facts
        self.assertTrue(any("ramipryl" in text.lower() for text in medication_facts(CASES["15"])))

    def test_frequency_requires_source(self):
        self.assertIn("unsupported_frequency", unsupported_details("Kilka razy w tygodniu.", {}, []))
        self.assertEqual(unsupported_details("Kilka razy w tygodniu.", {"timing": "Kilka razy w tygodniu"}, []), [])
        self.assertIn("unsupported_quantity", unsupported_details("Od kilku miesięcy.", {"onset": "Od wczoraj"}, []))
