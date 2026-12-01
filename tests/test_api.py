import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend.ai.patient import Communication, PatientTurn
from backend.main import app, voice


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.session = app.case_opening('1')['session_id']

    def tearDown(self):
        app.diagnosis_sessions.pop(self.session, None)

    def test_long_patient_reply_can_be_sent_back_and_spoken(self):
        text = 'Opowiadam lekarzowi o swoich dolegliwościach. ' * 45
        message = app.ChatMessage(text='Od kiedy?', history=[{'role': 'assistant', 'content': text}])
        self.assertEqual(message.history[0].content, text)
        with patch.object(voice.speech, 'synthesize', return_value=b'RIFFtest') as synthesize:
            response = voice.speak(voice.SpeechText(text=text))
        synthesize.assert_called_once_with(text.strip())
        self.assertEqual(response.media_type, 'audio/wav')
        self.assertEqual(response.body, b'RIFFtest')
        with self.assertRaises(ValidationError):
            app.ChatMessage(text='x' * 1501)

    def test_trust_threshold_and_bounds(self):
        for flags, trust, expected_score, expected_trust in [
            ((True, True, False), 50, 67, 62),
            ((True, False, False), 50, 33, 32),
            ((False, False, False), 10, 0, 0),
            ((True, True, True), 95, 100, 100),
        ]:
            turn = PatientTurn(reply='Rozumiem.', communication=Communication(
                respectful=flags[0], relevant=flags[1], acknowledges_concern=flags[2]),
                ready_for_plan=False, reaction='neutral', revealed={})
            with self.subTest(flags=flags, trust=trust), patch.object(app.patient, 'reply', return_value=turn):
                result = app.chat(app.ChatMessage(text='Jak się pan czuje?', trust=trust), '1')
            self.assertEqual(result['communication_score'], expected_score)
            self.assertEqual(result['trust'], expected_trust)

    def test_cases_start_at_fifty_in_both_difficulties(self):
        for difficulty in ('normal', 'hard'):
            result = app.case_opening('2', difficulty)
            self.assertEqual(result['trust'], 50)
            app.diagnosis_sessions.pop(result['session_id'])

    def test_tests_return_results_without_judging_indications(self):
        result = app.order_test(app.TestOrder(name='HbA1c'), '1')
        self.assertTrue(result['labs'])
        self.assertNotIn('indication', result)
        self.assertNotIn('matched_facts', result)

    def test_ambiguous_imaging_requires_body_region(self):
        with self.assertRaises(HTTPException) as error:
            app.order_test(app.TestOrder(name='rtg'), '7')
        self.assertEqual(error.exception.status_code, 422)

    def test_three_wrong_diagnoses_close_session_and_then_reveal_reference(self):
        for attempt in range(1, 4):
            result = app.submit_diagnosis(app.DiagnosisAnswer(
                session_id=self.session, disease='Niepasujące rozpoznanie'), '1')
            self.assertEqual(result['remaining'], 3 - attempt)
            self.assertEqual(result['closed'], attempt == 3)
            self.assertEqual(bool(result['reference']), attempt == 3)
        with self.assertRaises(HTTPException) as error:
            app.submit_diagnosis(app.DiagnosisAnswer(session_id=self.session, disease='Cokolwiek'), '1')
        self.assertEqual(error.exception.status_code, 409)

    def test_correct_diagnosis_finishes_on_first_attempt(self):
        result = app.submit_diagnosis(app.DiagnosisAnswer(
            session_id=self.session, disease=app.patient.DISEASES['1']['label']), '1')
        self.assertEqual(result['score'], 100)
        self.assertEqual(result['remaining'], 2)
        self.assertTrue(result['closed'])

    def test_same_diagnosis_does_not_allow_using_other_case_session(self):
        with patch.dict(app.patient.DISEASES, {'2': app.patient.DISEASES['1']}):
            with self.assertRaises(HTTPException) as error:
                app.submit_diagnosis(app.DiagnosisAnswer(
                    session_id=self.session, disease=app.patient.DISEASES['1']['label']), '2')
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(app.diagnosis_sessions[self.session]['attempts'], 0)

    def test_legacy_case_name_uses_the_same_session_case(self):
        result = app.submit_diagnosis(app.DiagnosisAnswer(
            session_id=self.session, disease=app.patient.DISEASES['1']['label']), 'checkup')
        self.assertEqual(result['score'], 100)
