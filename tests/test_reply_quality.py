import unittest

from backend.conversation.reply_quality import match_patient_gender, similar_reply


class ReplyQualityTests(unittest.TestCase):
    def test_patient_gender_is_independent_of_doctor(self):
        self.assertEqual(match_patient_gender("Pani doktor, chciałabym zapytać. Czy mogłabym prosić o wyjaśnienie?", "Mężczyzna"),
                         "Pani doktor, chciałbym zapytać. Czy mógłbym prosić o wyjaśnienie?")
        self.assertEqual(match_patient_gender("Przyszedłem na kontrolę i chciałbym zapytać.", "Kobieta"),
                         "Przyszłam na kontrolę i chciałabym zapytać.")

    def test_quotes_and_other_people_are_unchanged(self):
        text = 'Lekarka powiedziała: „Chciałabym zapytać”.'
        self.assertEqual(match_patient_gender(text, "Mężczyzna"), text)

    def test_repeated_single_sentence_is_detected(self):
        history = [{"role": "assistant", "content": "Boję się, że kolejne badania będą dla mnie obciążeniem."},
                   {"role": "user", "content": "Czy coś jeszcze?"}]
        self.assertTrue(similar_reply("Boję się, że kolejne badania będą dla mnie obciążeniem.", history))
        self.assertFalse(similar_reply("Nie przyjmuję żadnych leków.", history))
