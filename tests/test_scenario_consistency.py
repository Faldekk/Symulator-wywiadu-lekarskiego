import tempfile
import unittest
from pathlib import Path

from backend.data.migrate import migrate
from backend.data.repository import load_data
from backend.conversation.routing import select_facts


class ScenarioConsistencyTests(unittest.TestCase):
    def test_seed_database_matches_live_medication_routing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scenarios.sqlite3"
            migrate(path)
            seeded, diagnoses, _ = load_data(path)
            live, _, _ = load_data()
            self.assertEqual(len(seeded), 30)
            for key, case in seeded.items():
                self.assertEqual(case["symptoms"], live[key]["symptoms"])
                self.assertEqual(case["conversation"], live[key]["conversation"])
            self.assertNotIn("intensity", select_facts(seeded["2"], "Jakie leki pan przyjmuje?"))
            self.assertIn("clinical_context", seeded["13"]["source"])
            self.assertIn("Astma", diagnoses["13"]["note"])
