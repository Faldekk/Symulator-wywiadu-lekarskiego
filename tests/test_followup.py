import unittest
from unittest.mock import patch

from backend.ai.patient import CASES
from backend.conversation.followup import followup_topic
from backend.conversation import planner
from backend.conversation.reply_quality import match_patient_gender, similar_reply


class ContextTests(unittest.TestCase):
    def test_followup_uses_last_concrete_question(self):
        history = [{"role": "user", "content": "Od kiedy boli głowa?"},
                   {"role": "assistant", "content": "Od trzech dni."},
                   {"role": "user", "content": "A jak często?"}]
        self.assertEqual(followup_topic(history), "Od kiedy boli głowa?")
        with patch.object(planner, "urlopen") as request:
            plan = planner.plan_turn(CASES["2"], history)
        self.assertEqual(plan.intent, "question")
        self.assertTrue(plan.fact_keys)
        request.assert_not_called()

    def test_new_question_is_not_followup(self):
        self.assertIsNone(followup_topic([{"role": "user", "content": "Czy przyjmuje pan leki?"}]))

    def test_gender_and_paraphrase(self):
        self.assertEqual(match_patient_gender("Jestem zmęczona. Chciałabym odpocząć.", "Mężczyzna"),
                         "Jestem zmęczony. Chciałbym odpocząć.")
        history = [{"role": "assistant", "content": "Boję się, że kolejne badania będą obciążeniem."},
                   {"role": "user", "content": "Rozumiem."}]
        self.assertTrue(similar_reply("Obawiam się, że kolejne badania będą obciążeniem.", history))
