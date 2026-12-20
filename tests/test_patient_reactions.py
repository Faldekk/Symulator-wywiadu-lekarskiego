import io
import json
import unittest
from unittest.mock import patch

from backend.ai import patient
from backend.conversation import planner
from backend.main import app


class PatientReactionTests(unittest.TestCase):
    def test_clear_apology_repairs_memory_even_if_model_reports_patient_anger(self):
        data = dict(reply="Potrzebuję jeszcze chwili.",
                    communication=dict(respectful=False, relevant=False, acknowledges_concern=False),
                    reaction="dismissive", ready_for_plan=False, revealed={})
        response = io.BytesIO(json.dumps({"message": {"content": json.dumps(data)}}).encode())
        message = app.ChatMessage(text="Przepraszam za moje zachowanie. Porozmawiajmy spokojnie.",
                                  trust=32, emotion_memory={"hurt": 3})
        with patch.object(patient, "plan_turn") as classify, patch.object(patient, "urlopen", return_value=response):
            result = app.chat(message, "1")
        classify.assert_not_called()
        self.assertEqual(result["emotion_memory"], {"hurt": 1})
        self.assertEqual(result["trust"], 44)
        self.assertEqual(result["reply"], data["reply"])

    def test_visit_remembers_hurt_during_repair_and_keeps_personality(self):
        plan = planner.TurnPlan(intent="repair", questions=[], fact_keys=[])
        data = dict(reply="Dobrze, ale nadal trudno mi o tym mówić.",
                    communication=dict(respectful=True, relevant=True, acknowledges_concern=True),
                    reaction="neutral", ready_for_plan=False, revealed={})
        response = io.BytesIO(json.dumps({"message": {"content": json.dumps(data)}}).encode())
        message = app.ChatMessage(text="Przepraszam za moje słowa.", personality="reserved",
                                  emotion_memory={"hurt": 3})
        with patch.object(patient, "plan_turn", return_value=plan), patch.object(patient, "urlopen", return_value=response) as generate:
            result = app.chat(message, "1")
        prompt = json.loads(generate.call_args.args[0].data)["messages"][0]["content"]
        self.assertIn("powściągliwie", prompt)
        self.assertIn("napięcie", prompt)
        self.assertEqual(result["emotion_memory"], {"hurt": 1})
        self.assertEqual(app.ChatMessage(text="Dzień dobry").emotion_memory.hurt, 0)

    def test_short_dismissive_remarks_generate_reply_and_reduce_trust(self):
        for text in ('umierasz', 'każdy umrze'):
            data = dict(reply='Dlaczego pan tak do mnie mówi? To mnie przeraża.',
                        communication=dict(respectful=True, relevant=False, acknowledges_concern=True),
                        reaction='neutral', ready_for_plan=True, revealed={})
            response = io.BytesIO(json.dumps({'message': {'content': json.dumps(data)}}).encode())
            with self.subTest(text=text), patch.object(patient, 'plan_turn') as plan, patch.object(patient, 'urlopen', return_value=response) as generate:
                result = app.chat(app.ChatMessage(text=text, trust=50), '1')
                self.assertEqual(result['trust'], 32)
                self.assertEqual(result['reply'], data['reply'])
                self.assertFalse(result['plan_ready'])
                plan.assert_not_called()
                generate.assert_called_once()

    def test_dismissive_reply_is_regenerated_instead_of_fixed_template(self):
        base = dict(communication=dict(respectful=False, relevant=False, acknowledges_concern=False),
                    reaction='dismissive', ready_for_plan=False, revealed={})
        replies = ['Dziękuję za wyjaśnienie.', 'Nie życzę sobie obrażania mojej rodziny. Chcę porozmawiać z kimś innym.']
        responses = [io.BytesIO(json.dumps({'message': {'content': json.dumps(dict(base, reply=reply))}}).encode()) for reply in replies]
        plan = planner.TurnPlan(intent='dismissive', questions=[], fact_keys=[])
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', side_effect=responses) as generate:
            turn = patient.reply([{'role': 'user', 'content': 'Obrażanie rodziny połączone z diagnozą'}], patient.CASES['1'], 'normal', 50)
        self.assertEqual(turn.reply, replies[1])
        self.assertEqual(generate.call_count, 2)
        self.assertFalse(turn.communication.respectful)

    def test_selected_facts_and_literal_evidence_only(self):
        case = patient.CASES['2']
        key = next(iter(case['symptoms']))
        turn = dict(communication=dict(respectful=True, relevant=True, acknowledges_concern=True),
                    ready_for_plan=False, reaction='neutral', reply='Boli mnie głowa od trzech dni.',
                    revealed={key: 'Boli mnie głowa', 'invented': 'Boli mnie głowa'})
        response = io.BytesIO(json.dumps({'message': {'content': json.dumps(turn)}}).encode())
        plan = planner.TurnPlan(intent='question', questions=['Od kiedy?'], fact_keys=[key])
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', return_value=response) as request:
            result = patient.reply([{'role': 'user', 'content': 'Od kiedy?'}], case, 'normal', 50)
        self.assertEqual(result.revealed, {key: 'Boli mnie głowa'})
        payload = json.loads(request.call_args.args[0].data)
        self.assertIn(key, payload['messages'][0]['content'])
        self.assertEqual(payload['messages'][-1]['role'], 'user')
        self.assertNotIn('labs:', payload['messages'][0]['content'])

    def test_planner_filters_unknown_and_duplicate_keys(self):
        case = {'symptoms': {'onset': 'Od trzech dni.'}}
        data = dict(intent='question', questions=['Od kiedy?'], fact_keys=['onset', 'fake', 'onset'])
        response = io.BytesIO(json.dumps({'message': {'content': json.dumps(data)}}).encode())
        with patch.object(planner, 'urlopen', return_value=response):
            result = planner.plan_turn(case, [{'role': 'user', 'content': 'Od kiedy?'}])
        self.assertEqual(result.fact_keys, ['onset'])

    def test_planner_failure_uses_existing_cues(self):
        case = {'symptoms': {'onset': 'Od trzech dni.'}, 'conversation': {'question_cues': {'onset': ['od kiedy']}}}
        with patch.object(planner, 'urlopen', side_effect=OSError('offline')):
            result = planner.plan_turn(case, [{'role': 'user', 'content': 'Od kiedy?'}])
        self.assertEqual(result.fact_keys, ['onset'])

    def test_unknown_results_are_not_invented(self):
        case = {'symptoms': {}, 'patient_knowledge': {}}
        plan = planner.TurnPlan(intent='test_result', questions=['Jaki wynik?'], fact_keys=[])
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen') as generate:
            result = patient.reply([{'role': 'user', 'content': 'Jaki mam wynik?'}], case, 'normal', 50)
        self.assertIn('Nie znam', result.reply)
        generate.assert_not_called()

    def test_compound_question_keeps_matching_facts_and_removes_added_questions(self):
        case = {'symptoms': {'onset': 'Trzy dni.', 'intensity': '3/10.'},
                'conversation': {'question_cues': {'onset': ['od kiedy'], 'intensity': ['jak silny']}}}
        data = dict(intent='question', questions=['Czy wymiotuje pan?'], fact_keys=['onset'])
        response = io.BytesIO(json.dumps({'message': {'content': json.dumps(data)}}).encode())
        message = 'Od kiedy boli i jak silny jest ból?'
        with patch.object(planner, 'urlopen', return_value=response):
            result = planner.plan_turn(case, [{'role': 'user', 'content': message}])
        self.assertEqual(result.fact_keys, ['onset', 'intensity'])
        self.assertEqual(result.questions, [message])

    def test_reassurance_does_not_trigger_short_remark_guard(self):
        plan = planner.TurnPlan(intent='question', questions=[], fact_keys=[])
        turn = dict(communication=dict(respectful=True, relevant=True, acknowledges_concern=True),
                    ready_for_plan=False, reaction='neutral', reply='Dziękuję za wyjaśnienie.', revealed={})

        for message in ('Nie umiera pan. Rozumiem pana niepokój.', 'Poprzedni lekarz powiedział: umierasz.'):
            response = io.BytesIO(json.dumps({'message': {'content': json.dumps(turn)}}).encode())

            with self.subTest(message=message), patch.object(patient, 'plan_turn', return_value=plan) as classify, patch.object(patient, 'urlopen', return_value=response):
                result = patient.reply([{'role': 'user', 'content': message}], patient.CASES['2'], 'normal', 50)

            classify.assert_called_once()
            self.assertEqual(result.reaction, 'neutral')

    def test_followup_keeps_full_patient_knowledge_and_history(self):
        case = patient.CASES['2']

        history = [{'role': 'user', 'content': 'Kiedy najbardziej boli?'},
                   {'role': 'assistant', 'content': 'Po południu.'},
                   {'role': 'user', 'content': 'A od kiedy?'}]
        plan = planner.TurnPlan(intent='question', questions=['A od kiedy?'], fact_keys=[])

        turn = dict(communication=dict(respectful=True, relevant=True, acknowledges_concern=True),
                    ready_for_plan=False, reaction='neutral', reply='Od trzech dni.', revealed={})

        response = io.BytesIO(json.dumps({'message': {'content': json.dumps(turn)}}).encode())
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', return_value=response) as generate:
            patient.reply(history, case, 'normal', 50)

        payload = json.loads(generate.call_args.args[0].data)
        self.assertIn(case['symptoms']['onset'], payload['messages'][0]['content'])
        transcript = payload['messages'][-1]['content']
        for turn in history:
            self.assertIn(turn['content'], transcript)
        self.assertNotIn('diagnosis:', payload['messages'][0]['content'])

    def test_api_accepts_twenty_turn_pairs(self):
        history = [{'role': 'user' if i % 2 == 0 else 'assistant', 'content': 'Wiadomość'} for i in range(40)]
        self.assertEqual(len(app.ChatMessage(text='A kiedy?', history=history).history), 40)

    def test_doctor_role_response_is_retried(self):
        plan = planner.TurnPlan(intent='question', questions=['Jak mocno?'], fact_keys=['intensity'])
        base = dict(communication=dict(respectful=True, relevant=True, acknowledges_concern=True),
                    ready_for_plan=False, reaction='neutral', revealed={})
        responses = [io.BytesIO(json.dumps({'message': {'content': json.dumps(dict(base, reply=reply))}}).encode())
                     for reply in ('Zalecałbym konsultację z neurologiem.', 'Tak na trzy na dziesięć.')]
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', side_effect=responses) as generate:
            turn = patient.reply([{'role': 'user', 'content': 'Jak mocno?'}], patient.CASES['2'], 'normal', 50)
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(turn.reply, 'Tak na trzy na dziesięć.')

    def test_test_name_continues_existing_order_instead_of_resetting_context(self):
        history = [{'role': 'user', 'content': 'Zlecę badanie krwi.'},
                   {'role': 'assistant', 'content': 'Jakie badanie?'},
                   {'role': 'user', 'content': 'morfologia'}]
        plan = planner.TurnPlan(intent='test_order', questions=[], fact_keys=[])
        turn = dict(communication=dict(respectful=True, relevant=True, acknowledges_concern=True),
                    ready_for_plan=True, reaction='neutral', reply='Dobrze, zgłoszę się na pobranie.', revealed={})
        response = io.BytesIO(json.dumps({'message': {'content': json.dumps(turn)}}).encode())
        with patch.object(patient, 'plan_turn', return_value=plan) as classify, patch.object(patient, 'urlopen', return_value=response) as generate:
            result = patient.reply(history, patient.CASES['2'], 'normal', 50)
        classify.assert_called_once()
        generate.assert_called_once()
        self.assertEqual(result.reply, turn['reply'])
        payload = json.loads(generate.call_args.args[0].data)
        self.assertEqual(payload['messages'][-3:], history)

    def test_request_for_test_recommendations_stays_in_patient_role(self):
        plan = planner.TurnPlan(intent='medical_advice', questions=[], fact_keys=[])
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen') as generate:
            turn = patient.reply([{'role': 'user', 'content': 'Czy może pan zaproponować jakieś badania?'}], patient.CASES['1'], 'normal', 50)
        self.assertIn('pan mi doradzi', turn.reply)
        self.assertNotIn('HbA1c', turn.reply)
        self.assertFalse(turn.ready_for_plan)
        self.assertEqual(turn.revealed, {})
        generate.assert_not_called()

    def test_repeated_history_is_retried_without_shortening_valid_answers(self):
        previous = 'W pracy siedzę przy biurku. Waga ostatnio się nie zmieniła. Nie budzę się w nocy z pragnienia.'
        history = [{'role': 'assistant', 'content': previous}, {'role': 'user', 'content': 'Dlaczego przyszedł pan na kontrolę?'}]
        plan = planner.TurnPlan(intent='question', questions=[], fact_keys=[])
        base = dict(communication=dict(respectful=True, relevant=True, acknowledges_concern=True), ready_for_plan=False, reaction='neutral', revealed={})
        responses = [io.BytesIO(json.dumps({'message': {'content': json.dumps(dict(base, reply=reply))}}).encode()) for reply in (previous, 'Tata ma cukrzycę i chciałem sprawdzić, czy u mnie wszystko jest w porządku.')]
        with patch.object(patient, 'plan_turn', return_value=plan), patch.object(patient, 'urlopen', side_effect=responses) as generate:
            turn = patient.reply(history, patient.CASES['1'], 'normal', 50)
        self.assertEqual(generate.call_count, 2)
        self.assertIn('Tata ma cukrzycę', turn.reply)
        self.assertFalse(patient.repeats_previous_reply('Waga ostatnio się nie zmieniła.', history))

    def test_screenshot_question_does_not_depend_on_model_classification(self):
        with patch.object(patient, 'plan_turn') as plan, patch.object(patient, 'urlopen') as generate:
            turn = patient.reply([{'role': 'user', 'content': 'Dobra czy może mi pan zaproponować jakieś badania'}], patient.CASES['1'], 'normal', 50)
        plan.assert_not_called()
        generate.assert_not_called()
        self.assertIn('pan mi doradzi', turn.reply)
        for question in ('Jakie badania miał pan wcześniej?', 'Czy poprzedni lekarz zaproponował panu badania?', 'Czy może pan przypomnieć swoje poprzednie badania?'):
            self.assertFalse(patient.requests_medical_advice(patient.normalize_test_name(question)))
