"""Fix sessions: translated strings that fail a Weblate check enter review with a named problem."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

import polib
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
from core import ReviewError, key
from demo import DemoClient
from exemptions import Exemptions
from translation import generate_proposals
from weblate import BASE, Client, WeblateHTTPError
from workspace import Workspace
from test_review import fixture
from test_workspace import downloads

ENGLISH = fixture().replace('#, fuzzy\n', '')
TRANSLATED = fixture('Hola  %s').replace('#, fuzzy\n', '')
GREETING = key(polib.POEntry(msgctxt='greeting', msgid='Hello %s'))
UNCHANGED = key(polib.POEntry(msgid='Unchanged'))
LINK = BASE + '/translate/wca/regulations/es_419/?checksum=1'


def reported():
    return {GREETING: {'checks': ['double_space'], 'web_url': LINK, 'target': ['Hola  %s']},
            UNCHANGED: {'checks': ['multiple_capital'], 'web_url': LINK, 'target': ['Sin cambios']}}


class FixSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.client = Mock()
        self.client.env_path = self.root / '.env'
        self.client.download.return_value = downloads(TRANSLATED, ENGLISH)
        self.client.failing_checks.return_value = reported()
        self.workspace = Workspace(self.root / 'data', self.client)

    def checks(self):
        return self.workspace.sync(mode='checks')

    def entry(self, state, entry_key):
        return next(item for item in state['entries'] if item['key'] == entry_key)

    def test_strings_failing_a_check_become_the_entries_of_the_session(self):
        state = self.checks()
        self.assertEqual(state['workspace']['candidate_count'], 2)
        self.assertEqual(state['workspace']['fix_count'], 1)
        entries = {item['key']: item for item in self.workspace.work['entries']}
        self.assertEqual(entries[GREETING]['fix'], ['Hola %s'])
        self.assertEqual(entries[GREETING]['problems'][0]['code'], 'double_space')
        self.assertTrue(entries[GREETING]['problems'][0]['name'] and entries[GREETING]['problems'][0]['description'])
        self.assertNotIn('fix', entries[UNCHANGED])
        self.assertEqual(entries[UNCHANGED]['web_url'], LINK)
        self.assertIn('fix session', state['workspace']['prompt'])

    def test_a_normal_sync_does_not_ask_weblate_for_checks(self):
        state = self.workspace.sync()
        self.client.failing_checks.assert_not_called()
        self.assertEqual(state['workspace']['candidate_count'], 0)
        self.assertNotIn('fix session', state['workspace']['prompt'])

    def test_a_string_that_changed_since_the_download_is_left_out_with_a_warning(self):
        self.client.failing_checks.return_value = dict(reported(), **{GREETING: {'checks': ['double_space'], 'web_url': LINK, 'target': ['Otro  texto %s']}})
        state = self.checks()
        self.assertEqual([item['key'] for item in self.workspace.work['entries']], [UNCHANGED])
        self.assertTrue(any(warning.startswith('1 strings with failing checks') for warning in state['workspace']['warnings']))

    def test_automatic_fixes_load_as_proposals_and_are_accepted_together(self):
        self.checks()
        state = self.workspace.fix_proposals()
        self.assertTrue(state['workspace']['ready'])
        self.assertEqual(self.entry(state, GREETING)['proposed'], ['Hola %s'])
        self.assertEqual(self.entry(state, UNCHANGED)['proposed'], ['Sin cambios'])
        self.workspace.accept_fixes('double_space', 0)
        review = self.workspace.review
        decision = review.document['decisions'][GREETING]
        self.assertEqual((decision['status'], decision['bulk']), ('accepted', 'double_space'))
        self.assertEqual(review.document['revision'], 1)
        self.assertEqual(review.approved_keys(), [GREETING])
        self.assertNotIn(UNCHANGED, review.document['decisions'])
        self.assertEqual(Workspace(self.root / 'data', self.client).review.document['decisions'][GREETING]['bulk'], 'double_space')
        with self.assertRaisesRegex(ReviewError, 'no pending automatic fixes'):
            self.workspace.accept_fixes('double_space', 1)

    def test_an_entry_the_reviewer_started_editing_is_not_accepted_in_bulk(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.review.decide(GREETING, {'status': 'pending', 'draft': ['Hola, %s']}, 0)
        with self.assertRaises(ReviewError):
            self.workspace.accept_fixes('double_space', 1)

    def test_not_a_problem_is_remembered_and_listed_until_weblate_stops_reporting_it(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.not_problem(UNCHANGED, 0)
        state = self.workspace.snapshot()
        self.assertTrue(self.entry(state, UNCHANGED)['not_problem'])
        self.assertEqual(self.entry(state, UNCHANGED)['decision']['status'], 'rejected')
        self.assertFalse(self.entry(state, GREETING)['not_problem'])
        self.assertEqual([(item['code'], item['web_url']) for item in state['workspace']['dismiss_list']], [('multiple_capital', LINK)])
        state = self.checks()
        self.assertEqual([item['key'] for item in self.workspace.work['entries']], [GREETING])
        self.assertEqual(len(state['workspace']['dismiss_list']), 1)
        self.client.failing_checks.return_value = {GREETING: reported()[GREETING]}
        self.assertEqual(self.checks()['workspace']['dismiss_list'], [])

    def test_a_false_alarm_leaves_the_other_check_pending(self):
        self.client.failing_checks.return_value = dict(reported(), **{
            UNCHANGED: dict(reported()[UNCHANGED], checks=['multiple_capital', 'end_stop'])
        })
        self.checks()
        entry = self.entry(self.workspace.fix_proposals(), UNCHANGED)
        first, second = entry['problems']
        with self.assertRaisesRegex(ReviewError, 'Choose one check'):
            self.workspace.not_problem(UNCHANGED, 0)
        with self.assertRaisesRegex(ReviewError, 'each false alarm'):
            self.workspace.decide(UNCHANGED, {'status': 'accepted'}, 0)
        self.workspace.not_problem(UNCHANGED, 0, problem_id=first['id'])
        state = self.workspace.snapshot()
        self.assertEqual(self.entry(state, UNCHANGED)['decision']['status'], 'pending')
        self.assertEqual([item['code'] for item in state['workspace']['dismiss_list']], [first['code']])
        self.workspace.not_problem(UNCHANGED, 1, problem_id=second['id'])
        self.assertEqual(self.entry(self.workspace.snapshot(), UNCHANGED)['decision']['status'], 'rejected')
        self.workspace.not_problem(UNCHANGED, 2, False, first['id'])
        self.assertEqual(self.entry(self.workspace.snapshot(), UNCHANGED)['decision']['status'], 'pending')
        self.checks()
        item = next(item for item in self.workspace.work['entries'] if item['key'] == UNCHANGED)
        self.assertEqual([problem['code'] for problem in item['problems']], [first['code']])

    def test_exemption_failures_do_not_persist_an_approval(self):
        self.checks()
        self.workspace.fix_proposals()
        with patch.object(self.workspace.exemptions, 'write', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.workspace.decide(UNCHANGED, {'status': 'accepted'}, 0)
        self.assertEqual(self.workspace.review.document['revision'], 0)
        self.assertNotIn(UNCHANGED, self.workspace.review.document['decisions'])
        with patch.object(self.workspace.review, 'commit', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.workspace.decide(UNCHANGED, {'status': 'accepted'}, 0)
        self.assertEqual(self.workspace.exemptions.records(), {})
        self.workspace.exemptions.path.write_text('invalid', encoding='utf-8')
        with self.assertRaisesRegex(ReviewError, 'exemptions.json'):
            self.workspace.decide(UNCHANGED, {'status': 'accepted'}, 0)
        self.assertEqual(self.workspace.review.document['revision'], 0)

    def test_changing_the_translation_brings_a_marked_check_back(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.not_problem(UNCHANGED, 0)
        self.client.download.return_value = downloads(TRANSLATED.replace('Sin cambios', 'Sin Cambio Alguno'), ENGLISH)
        self.client.failing_checks.return_value = dict(reported(), **{UNCHANGED: {'checks': ['multiple_capital'], 'web_url': LINK, 'target': ['Sin Cambio Alguno']}})
        self.checks()
        self.assertEqual({item['key'] for item in self.workspace.work['entries']}, {GREETING, UNCHANGED})

    def test_not_a_problem_can_be_undone(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.not_problem(UNCHANGED, 0)
        self.workspace.not_problem(UNCHANGED, 1, False)
        state = self.workspace.snapshot()
        self.assertFalse(self.entry(state, UNCHANGED)['not_problem'])
        self.assertEqual(self.entry(state, UNCHANGED)['decision']['status'], 'pending')
        self.assertEqual(state['workspace']['dismiss_list'], [])

    def test_a_false_alarm_saved_in_an_older_session_can_be_undone(self):
        self.checks()
        self.workspace.fix_proposals()
        item = self.workspace.problem_entry(UNCHANGED)
        self.workspace.exemptions.mark(self.workspace.marks(item))
        self.workspace.review.decide(UNCHANGED, {'status': 'rejected'}, 0)
        self.workspace.not_problem(UNCHANGED, 1, False)
        self.assertEqual(self.entry(self.workspace.snapshot(), UNCHANGED)['decision']['status'], 'pending')
        self.assertEqual(self.workspace.exemptions.records(), {})

    def test_a_fix_session_keeps_a_pending_source_change_for_the_next_normal_sync(self):
        changed = ENGLISH.replace('Hello %s', 'Hello again %s')
        self.client.download.return_value = downloads(ENGLISH, ENGLISH)
        self.workspace.sync()
        self.client.download.return_value = downloads(changed, changed)
        self.workspace.sync()
        self.client.failing_checks.return_value = {}
        self.checks()
        self.workspace.sync()
        self.assertIn('source_changed', self.workspace.work['entries'][0]['reasons'])

    def test_ai_fixes_only_the_entries_without_an_automatic_fix(self):
        self.checks()
        translator = Mock()
        translator.propose.side_effect = lambda model, context, progress=None: {'entries': [{'key': item['key'], 'target': ['Sin cambio'], 'note': ''} for item in context['requested_entries']]}
        state = generate_proposals(self.workspace, {'openai': translator}, 'openai', 'test-model')
        requested = translator.propose.call_args.args[1]['requested_entries']
        self.assertEqual([(item['original'], item['problems'][0]['code']) for item in requested], [(['Sin cambios'], 'multiple_capital')])
        self.assertEqual({item['key']: item['proposed'] for item in state['entries']}, {GREETING: ['Hola %s'], UNCHANGED: ['Sin cambio']})
        self.assertEqual(state['counts']['accepted'], 0)

    def test_a_provider_that_only_translates_from_english_is_refused(self):
        self.checks()
        with self.assertRaisesRegex(ReviewError, 'cannot repair'):
            generate_proposals(self.workspace, {'argos': Mock(machine_only=True)}, 'argos', 'test-model')

    def test_an_unreadable_exemption_file_stops_fix_sessions_but_not_other_reviews(self):
        (self.root / 'data').mkdir(exist_ok=True)
        (self.root / 'data' / 'exemptions.json').write_text('not json')
        with self.assertRaises(ReviewError):
            self.checks()
        with self.assertRaises(ReviewError):
            Exemptions(self.root / 'data').mark([], True)
        self.assertEqual((self.root / 'data' / 'exemptions.json').read_text(), 'not json')
        state = self.workspace.sync()
        self.assertTrue(any('exemptions.json' in warning for warning in state['workspace']['warnings']))

    def test_a_string_with_an_untranslated_form_is_left_to_the_normal_sync(self):
        untranslated = fixture('Hola  %s', {0: 'Un cubo', 1: ''}).replace('#, fuzzy\n', '')
        plural = key(polib.POEntry(msgctxt='plural', msgid='One cube', msgid_plural='Many cubes'))
        self.client.download.return_value = downloads(untranslated, ENGLISH)
        self.client.failing_checks.return_value = dict(reported(), **{plural: {'checks': ['plurals'], 'web_url': LINK, 'target': ['Un cubo', '']}})
        state = self.checks()
        self.assertNotIn(plural, [item['key'] for item in self.workspace.work['entries']])
        self.assertTrue(any('untranslated form' in warning for warning in state['workspace']['warnings']))
        self.assertTrue(self.workspace.fix_proposals()['workspace']['ready'])

    def test_a_string_that_needs_review_is_never_accepted_in_a_group(self):
        self.client.download.return_value = downloads(fixture('Hola  %s'), ENGLISH)
        self.checks()
        state = self.workspace.fix_proposals()
        self.assertEqual(self.entry(state, GREETING)['proposed'], ['Hola %s'])
        self.assertEqual(self.entry(state, GREETING)['reasons'], ['needs_review', 'problems'])
        with self.assertRaisesRegex(ReviewError, 'no pending automatic fixes'):
            self.workspace.accept_fixes('double_space', 0)

    def test_a_string_failing_two_checks_is_not_accepted_under_one_of_them(self):
        self.client.download.return_value = downloads(TRANSLATED.replace('Hola  %s', 'Hola  %s!'), ENGLISH)
        self.client.failing_checks.return_value = {GREETING: {'checks': ['double_space', 'end_exclamation'], 'web_url': LINK, 'target': ['Hola  %s!']}}
        self.checks()
        self.assertEqual(self.entry(self.workspace.fix_proposals(), GREETING)['proposed'], ['Hola %s'])
        for code in ('double_space', 'end_exclamation'):
            with self.assertRaisesRegex(ReviewError, 'no pending automatic fixes'):
                self.workspace.accept_fixes(code, 0)

    def test_a_pending_english_change_shows_in_the_fix_session_and_blocks_group_accept(self):
        changed = ENGLISH.replace('Hello %s', 'Hello again %s')
        again = key(polib.POEntry(msgctxt='greeting', msgid='Hello again %s'))
        self.client.download.return_value = downloads(ENGLISH, ENGLISH)
        self.workspace.sync()
        self.client.download.return_value = downloads(TRANSLATED.replace('Hello %s', 'Hello again %s'), changed)
        self.client.failing_checks.return_value = {again: {'checks': ['double_space'], 'web_url': LINK, 'target': ['Hola  %s']}}
        self.checks()
        item = self.workspace.work['entries'][0]
        self.assertEqual((item['reasons'], item['previous_source']), (['source_changed', 'problems'], ['Hello %s']))
        self.workspace.fix_proposals()
        with self.assertRaisesRegex(ReviewError, 'no pending automatic fixes'):
            self.workspace.accept_fixes('double_space', 0)

    def test_a_later_decision_withdraws_the_not_a_problem_mark(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.not_problem(GREETING, 0)
        self.assertEqual(len(self.workspace.snapshot()['workspace']['dismiss_list']), 1)
        self.workspace.decide(GREETING, {'status': 'accepted'}, 1)
        state = self.workspace.snapshot()
        self.assertFalse(self.entry(state, GREETING)['not_problem'])
        self.assertEqual(state['workspace']['dismiss_list'], [])
        self.assertEqual(self.workspace.review.approved_keys(), [GREETING])

    def test_accepting_an_unchanged_proposal_counts_as_not_a_problem(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.decide(UNCHANGED, {'status': 'accepted'}, 0)
        state = self.workspace.snapshot()
        self.assertTrue(self.entry(state, UNCHANGED)['not_problem'])
        self.assertEqual([item['code'] for item in state['workspace']['dismiss_list']], ['multiple_capital'])
        self.assertEqual(self.workspace.review.approved_keys(), [])
        self.checks()
        self.assertEqual([item['key'] for item in self.workspace.work['entries']], [GREETING])

    def test_changing_the_text_after_accepting_it_unchanged_withdraws_the_mark(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.decide(UNCHANGED, {'status': 'edited', 'values': ['Sin cambios']}, 0)
        self.assertEqual(len(self.workspace.snapshot()['workspace']['dismiss_list']), 1)
        self.workspace.decide(UNCHANGED, {'status': 'edited', 'values': ['Sin Cambios']}, 1)
        state = self.workspace.snapshot()
        self.assertEqual((self.entry(state, UNCHANGED)['not_problem'], state['workspace']['dismiss_list']), (False, []))
        self.workspace.decide(UNCHANGED, {'status': 'accepted'}, 2)
        self.workspace.decide(UNCHANGED, {'status': 'pending'}, 3)
        self.assertEqual(self.workspace.snapshot()['workspace']['dismiss_list'], [])

    def test_actions_from_a_stale_tab_are_refused_as_stale(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.review.decide(UNCHANGED, {'status': 'rejected'}, 0)
        for action in (lambda: self.workspace.accept_fixes('double_space', 0), lambda: self.workspace.not_problem(UNCHANGED, 0)):
            with self.assertRaisesRegex(ReviewError, 'another tab'):
                action()
        self.assertEqual(self.workspace.snapshot()['workspace']['dismiss_list'], [])

    def test_a_group_accept_record_survives_saving_the_decision_again(self):
        self.checks()
        self.workspace.fix_proposals()
        self.workspace.accept_fixes('double_space', 0)
        self.workspace.decide(GREETING, {'status': 'accepted'}, 1)
        self.assertEqual(self.workspace.review.document['decisions'][GREETING]['bulk'], 'double_space')


class FailingChecksClientTests(unittest.TestCase):
    def client(self, pages):
        client = Client('/nonexistent', 'locales', 'de')
        client.token = lambda: ''

        def get(path):
            self.assertTrue(path.startswith('/api/translations/wca/locales/de/units/'), path)
            return json.dumps({'results': pages.get(parse_qs(urlsplit(path).query)['q'][0], []), 'next': None})
        client.get = Mock(side_effect=get)
        return client

    def test_each_failing_unit_gets_its_checks_its_key_and_only_a_weblate_link(self):
        clock = {'id': 1, 'context': 'events->clock', 'source': ['Clock'], 'target': ['Clock'], 'web_url': LINK}
        cubes = {'id': 2, 'context': 'cubes', 'source': ['One cube', '%{count} cubes'], 'target': ['Ein Würfel', '%{count} Würfel'], 'web_url': 'https://other.example/steal'}
        result = self.client({'has:check': [clock, cubes], 'check:same': [clock], 'check:multiple_capital': [clock]}).failing_checks()
        first = result[key(polib.POEntry(msgctxt='events->clock', msgid='Clock'))]
        self.assertEqual((sorted(first['checks']), first['web_url'], first['target']), (['multiple_capital', 'same'], LINK, ['Clock']))
        self.assertEqual(result[key(polib.POEntry(msgctxt='cubes', msgid='One cube', msgid_plural='%{count} cubes'))], {'checks': ['other'], 'web_url': None, 'target': ['Ein Würfel', '%{count} Würfel']})

    def test_check_search_cannot_attach_to_an_older_target(self):
        original = {'id': 1, 'context': 'clock', 'source': ['Clock'], 'target': ['Uhr']}
        changed = dict(original, target=['Uhr.'])
        with self.assertRaisesRegex(ReviewError, 'changed during the check scan'):
            self.client({'has:check': [original], 'check:end_stop': [changed]}).failing_checks()

    def test_a_check_the_server_refuses_to_search_is_skipped(self):
        clock = {'id': 1, 'context': 'events->clock', 'source': ['Clock'], 'target': ['Clock'], 'web_url': LINK}
        client = self.client({'has:check': [clock], 'check:multiple_capital': [clock]})
        answer = client.get.side_effect

        def get(path):
            if 'check%3Asame' in path:
                raise WeblateHTTPError(400, path, 'Unknown check.')
            return answer(path)
        client.get = Mock(side_effect=get)
        self.assertEqual(client.failing_checks()[key(polib.POEntry(msgctxt='events->clock', msgid='Clock'))]['checks'], ['multiple_capital'])

    def test_a_translation_without_failing_checks_costs_one_request(self):
        client = self.client({})
        self.assertEqual(client.failing_checks(), {})
        self.assertEqual(client.get.call_count, 1)


class DemoCheckTests(unittest.TestCase):
    def test_the_demo_shows_a_fix_session_without_network_or_credentials(self):
        with tempfile.TemporaryDirectory() as tmp, patch('workspace.load_token', side_effect=AssertionError('no credentials')), patch('urllib.request.OpenerDirector.open', side_effect=AssertionError('no network')):
            workspace = Workspace(tmp, DemoClient(delay=0))
            self.assertEqual(workspace.sync('locales', mode='checks')['workspace']['candidate_count'], 2)
            proposed = {item['context']: item['proposed'] for item in workspace.fix_proposals()['entries']}
            self.assertEqual(proposed, {'demo->saved': ['Tus resultados fueron guardados.'], 'demo->clock': ['Clock']})


if __name__ == '__main__':
    unittest.main()
