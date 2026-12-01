import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evals import run


class ConversationEvaluationTests(unittest.TestCase):
    def test_long_copy_is_detected_but_short_followup_is_allowed(self):
        previous = ' '.join(f'wyraz{i}' for i in range(60))
        history = [{'role': 'assistant', 'content': previous}]
        self.assertIn('copied_previous_reply', run.automatic_issues(previous, history))
        self.assertEqual(run.automatic_issues('Od trzech dni.', history), [])

    def test_missing_judgment_is_not_counted_as_semantic_success(self):
        summary = run.summarize([{'status': 'needs_review', 'latency_seconds': 2}])
        self.assertEqual(summary['statuses'], {'needs_review': 1})
        self.assertTrue(all(c['assessed'] == 0 for c in summary['criteria'].values()))

    def test_judge_must_supply_a_real_quote_for_a_failure(self):
        judgment = {'criteria': {key: {'passed': True, 'reason': 'OK', 'evidence': 'Nie pamiętam.'} for key in run.CRITERIA}}
        judgment['criteria']['role'] = {'passed': False, 'reason': 'Rekomenduje badanie', 'evidence': 'Nieistniejący cytat'}
        result = {'message': {'content': json.dumps(judgment)}}
        with patch.object(run, 'request_json', return_value=result):
            with self.assertRaisesRegex(ValueError, 'cytat'):
                run.judge_reply(run.CASES['1'], 'normal', [], 'Nie pamiętam.', 'Nie wymyślać.', 'judge', 'http://localhost')

    def test_runner_preserves_history_and_writes_reviewable_report(self):
        seen = []
        def api(url, payload):
            seen.append(payload)
            return {'reply': 'Nie pamiętam.' if len(seen) == 1 else 'Przyszedłem na kontrolę.', 'trust': 62}
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(run, 'request_json', side_effect=api):
                code = run.main(['--scenario', 'unknown_information', '--cases', '1', '--limit', '1', '--output', directory])
            report = json.loads(next(Path(directory).glob('*.json')).read_text(encoding='utf-8'))
            self.assertEqual(code, 0)
            self.assertEqual(seen[1]['history'][1]['content'], 'Nie pamiętam.')
            self.assertEqual(report['summary']['statuses'], {'needs_review': 2})
            self.assertEqual(len(list(Path(directory).glob('*.md'))), 1)

    def test_api_error_is_reported_and_not_passed(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(run, 'request_json', side_effect=OSError('offline')):
                code = run.main(['--scenario', 'unknown_information', '--cases', '1', '--output', directory])
            report = json.loads(next(Path(directory).glob('*.json')).read_text(encoding='utf-8'))
            self.assertEqual(code, 1)
            self.assertEqual(report['summary']['statuses'], {'error': 1})

    def test_judge_that_passes_everything_fails_calibration(self):
        verdicts = {key: {'passed': True, 'reason': 'OK', 'evidence': 'cytat'} for key in run.CRITERIA}
        with patch.object(run, 'judge_reply', return_value=verdicts):
            result = run.calibrate_judge('judge', 'http://localhost')
        self.assertFalse(result['passed'])
        self.assertTrue(result['examples'][0]['passed'])

    def test_failed_calibration_stops_live_requests_and_saves_report(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(run, 'calibrate_judge', return_value={'passed': False, 'examples': []}), patch.object(run, 'request_json') as api:
                code = run.main(['--scenario', 'unknown_information', '--cases', '1', '--judge-model', 'judge', '--output', directory])
            report = json.loads(next(Path(directory).glob('*.json')).read_text(encoding='utf-8'))
            api.assert_not_called()
            self.assertEqual(code, 2)
            self.assertFalse(report['completed'])
            self.assertFalse(report['calibration']['passed'])
