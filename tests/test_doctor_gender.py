import io
import json
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from backend.ai import patient
from backend.conversation.planner import TurnPlan
from backend.main import app


class DoctorGenderTests(unittest.TestCase):
    def test_api_defaults_and_rejects_unknown_gender(self):
        self.assertEqual(app.ChatMessage(text='Dzień dobry').doctor_gender, 'male')
        with self.assertRaises(ValidationError):
            app.ChatMessage(text='Dzień dobry', doctor_gender='other')
        response = app.case_opening('1', 'normal', 'female')
        self.assertEqual(response['doctor_gender'], 'female')
        schema = app.app.openapi()
        parameter = next(p for p in schema['paths']['/api/case']['get']['parameters'] if p['name'] == 'doctor_gender')
        self.assertEqual(parameter['schema']['enum'], ['male', 'female'])

    def test_api_passes_gender_to_patient(self):
        turn = patient.PatientTurn(reply='Dobrze.', communication=patient.Communication(respectful=True, relevant=True, acknowledges_concern=True), ready_for_plan=False, reaction='neutral', revealed={})
        with patch.object(patient, 'reply', return_value=turn) as generate:
            app.chat(app.ChatMessage(text='Jak się pan czuje?', doctor_gender='female'), '1')
        self.assertEqual(generate.call_args.args[-1], 'female')

    def test_static_replies_address_selected_doctor(self):
        for gender, form in [('male', 'pan'), ('female', 'pani')]:
            for text in ['umierasz', 'każdy umrze', 'morfologia', 'Czy może mi pan zaproponować jakieś badania?']:
                with self.subTest(gender=gender, text=text):
                    turn = patient.reply([{'role': 'user', 'content': text}], patient.CASES['9'], 'normal', 50, gender)
                    self.assertIn(form, turn.reply)
                    self.assertFalse(patient.wrong_doctor_address(turn.reply, gender))
                    self.assertNotIn('Liczyłem', turn.reply)

    def test_generated_reply_keeps_patient_gender_and_retries_wrong_address(self):
        case = patient.CASES['1']
        base = dict(communication=dict(respectful=True, relevant=True, acknowledges_concern=True), ready_for_plan=False, reaction='neutral', revealed={})
        responses = [io.BytesIO(json.dumps({'message': {'content': json.dumps(dict(base, reply=reply))}}).encode()) for reply in ['Przyszedłem na kontrolę, jak mówi pan.', 'Przyszedłem na kontrolę, jak mówi pani.']]
        plan = TurnPlan(intent='question', questions=[], fact_keys=[])
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', side_effect=responses) as generate:
            result = patient.reply([{'role': 'user', 'content': 'Po co pan przyszedł?'}], case, 'normal', 50, 'female')
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(result.reply, 'Przyszedłem na kontrolę, jak mówi pani.')
        payload = json.loads(generate.call_args.args[0].data)
        self.assertIn('KOBIETA, LEKARKA', payload['messages'][0]['content'])
        self.assertIn('Mężczyzna', payload['messages'][0]['content'])

    def test_other_people_and_quoted_doctor_are_not_globally_rewritten(self):
        self.assertFalse(patient.wrong_doctor_address('Ta pani pracuje w rejestracji.', 'male'))
        self.assertFalse(patient.wrong_doctor_address('Poprzedni lekarz powiedział: „Mówi pan niejasno”.', 'female'))

    def test_patient_and_doctor_gender_are_independent(self):
        plan = TurnPlan(intent='question', questions=[], fact_keys=[])
        for case_id, own_form in [('1', 'Przyszedłem'), ('9', 'Przyszłam')]:
            for gender, address in [('male', 'pan'), ('female', 'pani')]:
                with self.subTest(case=case_id, doctor=gender):
                    answer = own_form + ' po poradę. Może ' + address + ' mi to wyjaśnić?'
                    turn = dict(reply=answer, communication=dict(respectful=True, relevant=True, acknowledges_concern=True), ready_for_plan=False, reaction='neutral', revealed={})
                    response = io.BytesIO(json.dumps({'message': {'content': json.dumps(turn)}}).encode())
                    with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', return_value=response) as generate:
                        result = patient.reply([{'role': 'user', 'content': 'Co pana lub panią sprowadza?'}], patient.CASES[case_id], 'normal', 50, gender)
                    self.assertEqual(result.reply, answer)
                    self.assertEqual(generate.call_count, 1)
                    self.assertIn(own_form, result.reply)

    def test_plan_fallbacks_use_female_address(self):
        for intent, text in [('dismissive', 'Odpuść sobie te obawy.'), ('test_result', 'Jaki był wynik?')]:
            with self.subTest(intent=intent), patch.object(patient, 'plan_turn', return_value=TurnPlan(intent=intent, questions=[], fact_keys=[])):
                turn = patient.reply([{'role': 'user', 'content': text}], patient.CASES['1'], 'normal', 50, 'female')
            self.assertIn('pani', turn.reply)
            self.assertFalse(patient.wrong_doctor_address(turn.reply, 'female'))

    def test_past_tense_agrees_with_doctor_gender(self):
        self.assertTrue(patient.wrong_doctor_address('Jak powiedział pani wcześniej.', 'female'))
        self.assertFalse(patient.wrong_doctor_address('Jak powiedziała pani wcześniej.', 'female'))
        self.assertTrue(patient.wrong_doctor_address('Jak powiedziała pan wcześniej.', 'male'))
        self.assertFalse(patient.wrong_doctor_address('Jak powiedział pan wcześniej.', 'male'))

    def test_direct_doctor_titles_match_gender_but_quotes_stay_unchanged(self):
        self.assertTrue(patient.wrong_doctor_address('Panie doktorze, bardzo się martwię.', 'female'))
        self.assertTrue(patient.wrong_doctor_address('Pani doktor, bardzo się martwię.', 'male'))
        self.assertFalse(patient.wrong_doctor_address('Pani doktor, bardzo się martwię.', 'female'))
        self.assertFalse(patient.wrong_doctor_address('Panie doktorze, bardzo się martwię.', 'male'))
        self.assertFalse(patient.wrong_doctor_address('Powiedziałem wcześniej: „Panie doktorze, bardzo się martwię”.', 'female'))
        self.assertFalse(patient.wrong_doctor_address('Powiedziałam wcześniej: „Pani doktor, bardzo się martwię”.', 'male'))

    def test_incomplete_json_is_retried_with_female_address(self):
        plan = TurnPlan(intent='question', questions=[], fact_keys=[])
        valid = dict(reply='Przyszedłem po poradę. Może pani mi to wyjaśnić?', communication=dict(respectful=True, relevant=True, acknowledges_concern=True), ready_for_plan=False, reaction='neutral', revealed={})
        incomplete = io.BytesIO(json.dumps({'message': {'content': '{"reply":"Przyszedłem'}}).encode())
        complete = io.BytesIO(json.dumps({'message': {'content': json.dumps(valid)}}).encode())
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', side_effect=[incomplete, complete]) as generate:
            turn = patient.reply([{'role': 'user', 'content': 'Co pana sprowadza?'}], patient.CASES['1'], 'normal', 50, 'female')
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(turn.reply, valid['reply'])
        instructions = json.loads(generate.call_args.args[0].data)['messages'][0]['content']
        self.assertIn('kompletny JSON', instructions)
        self.assertIn('KOBIETA, LEKARKA', instructions)

    def test_two_invalid_json_responses_keep_value_error_and_call_limit(self):
        plan = TurnPlan(intent='question', questions=[], fact_keys=[])
        responses = [io.BytesIO(b'{'), io.BytesIO(b'{')]
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', side_effect=responses) as generate:
            with self.assertRaises(ValueError):
                patient.reply([{'role': 'user', 'content': 'Co pana sprowadza?'}], patient.CASES['1'], 'normal', 50, 'female')
        self.assertEqual(generate.call_count, 2)
