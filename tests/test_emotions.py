import unittest

from backend.conversation.emotions import EmotionMemory, advance, describe


class EmotionMemoryTests(unittest.TestCase):
    def test_hurt_persists_after_neutral_question(self):
        initial = EmotionMemory()
        hurt = advance(initial, "dismissive", "dismissive")
        next_turn = advance(hurt, "neutral", "question")
        self.assertEqual(initial.hurt, 0)
        self.assertGreater(next_turn.hurt, 0)
        self.assertIn("napięcie", describe(next_turn))

    def test_repair_is_gradual_and_supportive_turns_calm_patient(self):
        hurt = advance(EmotionMemory(), "neutral", "dismissive")
        repaired = advance(hurt, "supportive", "repair")
        self.assertGreater(repaired.hurt, 0)
        self.assertLess(repaired.hurt, hurt.hurt)
        self.assertEqual(advance(repaired, "supportive", "explanation").hurt, 0)

    def test_repeated_dismissal_accumulates_and_is_bounded(self):
        memory = EmotionMemory()
        for _ in range(10):
            memory = advance(memory, "dismissive", "question")
        self.assertEqual(memory.hurt, 6)
        for _ in range(10):
            memory = advance(memory, "neutral", "question")
        self.assertEqual(memory.hurt, 0)
