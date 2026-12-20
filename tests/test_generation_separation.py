import io
import json
import unittest
from unittest.mock import patch
from backend.ai import patient
from backend.conversation.planner import TurnPlan


class GenerationSeparationTests(unittest.TestCase):
    def test_generator_returns_only_speech_and_application_evaluates(self):
        plan = TurnPlan(intent="question", questions=[], fact_keys=[])
        response = io.BytesIO(json.dumps({"message": {"content": json.dumps({"reply": "Czuję się dobrze."})}}).encode())
        with patch.object(patient, "plan_turn", return_value=plan), patch.object(patient, "urlopen", return_value=response) as request:
            turn = patient.reply([{"role": "user", "content": "Jak samopoczucie?"}], patient.CASES["1"], "normal", 50)
        payload = json.loads(request.call_args.args[0].data)
        self.assertEqual(set(payload["format"]["properties"]), {"reply"})
        self.assertTrue(turn.communication.respectful)
        self.assertFalse(turn.ready_for_plan)

    def test_unknown_medication_is_explicit(self):
        context = patient.patient_context(patient.CASES["1"])
        self.assertTrue(context["unknown_information"]["medication"])
        self.assertIn("Brak zapisu", context["unknown_information"]["rule"])

    def test_invented_history_is_not_used_as_fact(self):
        plan = TurnPlan(intent="question", questions=[], fact_keys=[])
        response = io.BytesIO(json.dumps({"message": {"content": json.dumps({"reply": "Czuję się dobrze."})}}).encode())
        history = [{"role": "assistant", "content": "Od 99 dni mam problem."},
                   {"role": "user", "content": "Jak samopoczucie?"}]
        with patch.object(patient, "plan_turn", return_value=plan), patch.object(patient, "urlopen", return_value=response) as request:
            patient.reply(history, patient.CASES["1"], "normal", 50)
        self.assertNotIn("99 dni", json.dumps(json.loads(request.call_args.args[0].data)["messages"], ensure_ascii=False))
        self.assertIn("99 dni", history[0]["content"])

    def test_role_confusion_after_apology_uses_patient_response(self):
        replies = [io.BytesIO(json.dumps({"message": {"content": json.dumps({"reply": "Czy ma pani objawy?"})}}).encode()) for _ in range(2)]
        with patch.object(patient, "urlopen", side_effect=replies):
            turn = patient.reply([{"role": "user", "content": "Przepraszam za moje zachowanie."}], patient.CASES["9"], "normal", 50, "female", personality="reserved")
        self.assertEqual(turn.reaction, "supportive")
        self.assertNotIn("objawy", turn.reply)
        self.assertEqual(turn._intent, "repair")

    def test_unknown_onset_does_not_repeat_symptom_list(self):
        with patch.object(patient, "urlopen") as request:
            turn = patient.reply([{"role": "user", "content": "A od kiedy?"}], patient.CASES["10"], "normal", 50)
        request.assert_not_called()
        self.assertIn("Nie pamiętam", turn.reply)
        self.assertNotIn("tarczyc", turn.reply)

    def test_apology_does_not_turn_patient_into_doctor(self):
        for bad in ("Nie dramatyzuj. To rozmowa o twoim zdrowiu.", "Rozumiem, że możesz czuć się zirytowana."):
            with self.subTest(reply=bad):
                responses = [io.BytesIO(json.dumps({"message": {"content": json.dumps({"reply": bad})}}).encode()) for _ in range(2)]
                with patch.object(patient, "urlopen", side_effect=responses):
                    turn = patient.reply([{"role": "user", "content": "Przepraszam za moje zachowanie."}], patient.CASES["9"], "normal", 50, "female", personality="skeptical")
                self.assertNotEqual(turn.reply, bad)
                self.assertEqual(turn._intent, "repair")
