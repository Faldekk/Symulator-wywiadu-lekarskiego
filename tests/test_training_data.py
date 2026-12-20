"""Sprawdzić dane do treningu bez uruchamiania GPU."""
import json
import unittest

from backend.ai.patient import PatientTurn
from training.prepare import ROOT, generate


class TrainingDataTests(unittest.TestCase):
    def test_dialogues_are_unique_and_have_valid_labels(self):
        rows = json.loads((ROOT / "dialogues.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), len({(r.get("sex"), r["doctor"], r["reply"]) for r in rows}))
        for row in rows:
            self.assertIn(row["personality"], {"balanced", "talkative", "reserved", "anxious", "skeptical"})
            self.assertIn(row["split"], {"train", "validation"})
            self.assertIn(row["kind"], {"insult", "repair", "support", "news", "question", "frustration", "plan", "quote", "context"})
            self.assertTrue(row["reply"].strip())

    def test_generated_targets_and_split(self):
        data = generate()
        replies = {}
        for split, rows in data.items():
            self.assertTrue(rows)
            replies[split] = set()
            for row in rows:
                turn = PatientTurn.model_validate_json(row["messages"][-1]["content"])
                replies[split].add(turn.reply)
        self.assertFalse(replies["train"] & replies["validation"])


if __name__ == "__main__":
    unittest.main()
