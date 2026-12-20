"""Sprawdzić szybkie ścieżki bez wywoływania modelu."""
import unittest
from unittest.mock import patch

from backend.conversation import planner
from backend.ai import patient


class FastPathTests(unittest.TestCase):
    def test_simple_question_skips_model(self):
        with patch.object(planner, "urlopen") as request:
            plan = planner.plan_turn(patient.CASES["2"], [{"role": "user", "content": "Od kiedy trwają te dolegliwości?"}])
        self.assertEqual(plan.intent, "question")
        request.assert_not_called()

    def test_mixed_message_still_uses_planner(self):
        self.assertIsNone(planner.simple_question(patient.CASES["2"], "Od kiedy boli? Ale pan zmyśla."))
