"""Consistency: the reviewer chooses one translation of a repeated text or term, and the strings using another one enter a fix session."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

import polib
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
from consistency import group_id
from core import ReviewError, key
from glossary_store import GlossaryStore
from workspace import Workspace
from test_workspace import downloads

STRINGS = [
    ('menu', 'Save', 'Guardar'), ('dialog', 'Save', 'Salvar'), ('toolbar', 'Save', 'Guardar'),
    ('sign', 'Each competitor signs.', 'Cada competidor firma.'),
    ('ask', 'A competitor may ask.', 'Un participante puede preguntar.'),
    ('wait', 'The competitor waits for %{name}.', 'El concursante espera a %{name}.'),
    ('decide', 'The Delegate decides.', 'El delegado de la WCA decide.'),
    ('present', 'A Delegate is present.', 'Hay un delegado presente.'),
]


def catalog(translated):
    po = polib.POFile()
    po.metadata = {'Language': 'es_419' if translated else 'en', 'Content-Type': 'text/plain; charset=UTF-8', 'Plural-Forms': 'nplurals=2; plural=(n != 1);'}
    for context, english, spanish in STRINGS:
        po.append(polib.POEntry(msgctxt=context, msgid=english, msgstr=spanish if translated else english, comment='Button of the dialog' if context == 'dialog' else ''))
    return str(po)


def entry_key(context):
    return key(polib.POEntry(msgctxt=context, msgid=next(english for name, english, _ in STRINGS if name == context)))


SAVE = {'id': group_id('repeat', 'Save'), 'keep': 'Guardar', 'replace': ['Salvar']}
COMPETITOR = {'id': group_id('term', 'competitor'), 'term': 'competitor', 'renderings': ['competidor', 'participante', 'concursante'], 'keep': 'competidor', 'replace': ['participante', 'concursante']}
DELEGATE = {'id': group_id('term', 'Delegate'), 'term': 'Delegate', 'renderings': ['delegado de la WCA', 'delegado'], 'keep': 'delegado de la WCA', 'replace': ['delegado']}


class ConsistencySessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.client = Mock()
        self.client.env_path = self.root / '.env'
        self.client.download.return_value = downloads(catalog(True), catalog(False))
        self.workspace = Workspace(self.root / 'data', self.client)
        (self.root / 'defaults').mkdir()
        self.workspace.glossaries = GlossaryStore(self.root / 'data', self.root / 'defaults')
        self.workspace.sync()

    def observe(self, observations, **changes):
        work = self.workspace.work
        payload = dict({'version': 1, 'session_id': work['session_id'], 'base_sha256': work['base_sha256'], 'observations': observations}, **changes)
        (self.workspace.directory(self.workspace.active_id) / 'observations.json').write_text(json.dumps(payload), encoding='utf-8')

    def competitor_observations(self):
        return [{'term': 'competitor', 'rendering': rendering, 'context': context, 'source': english}
                for context, english, rendering in (('sign', 'Each competitor signs.', 'competidor'), ('ask', 'A competitor may ask.', 'participante'), ('wait', 'The competitor waits for %{name}.', 'concursante'))]

    def fix(self, choices):
        if isinstance(choices, list):
            keys = list(self.workspace.review.original.by_key)
            choices = [dict(choice, keys=choice.get('keys', keys)) for choice in choices]
        return self.workspace.sync(mode='consistency', choices=choices)

    def test_a_text_with_two_translations_is_listed_with_its_counts(self):
        result = self.workspace.consistency()
        self.assertEqual([(group['kind'], group['source'], [(item['text'], item['count']) for item in group['renderings']]) for group in result['groups']],
                         [('repeat', 'Save', [('Guardar', 2), ('Salvar', 1)])])
        self.assertFalse(result['loaded'])
        self.assertIn('observations.json', result['prompt'])

    def test_the_chosen_translation_is_proposed_for_the_strings_using_another_one(self):
        state = self.fix([SAVE])
        self.assertEqual((state['workspace']['mode'], state['workspace']['candidate_count']), ('consistency', 1))
        item = self.workspace.work['entries'][0]
        self.assertEqual((item['key'], item['fix'], item['problems'][0]['code'], item['problems'][0]['detail']), (entry_key('dialog'), ['Guardar'], 'repeat', 'Salvar → Guardar'))
        self.assertEqual(self.workspace.fix_proposals()['entries'][0]['proposed'], ['Guardar'])
        self.workspace.accept_fixes('repeat', 0)
        self.assertEqual(self.workspace.review.approved_keys(), [entry_key('dialog')])

    def test_apply_only_queues_selected_unchanged_entries(self):
        target = polib.pofile(catalog(True))
        target.find('Save', msgctxt='toolbar').msgstr = 'Salvar'
        self.client.download.return_value = downloads(str(target), catalog(False))
        self.fix([dict(SAVE, keys=[entry_key('dialog')])])
        self.workspace.fix_proposals()
        self.workspace.accept_fixes('repeat', 0)
        self.assertEqual(self.workspace.review.approved_keys(), [entry_key('dialog')])

    def test_selected_entry_that_changed_is_left_out(self):
        english, target = (polib.pofile(catalog(translated)) for translated in (False, True))
        for po, value in ((english, 'Save'), (target, 'Salvar')):
            po.append(polib.POEntry(msgctxt='secondary', msgid='Save', msgstr=value))
        self.client.download.return_value = downloads(str(target), str(english))
        self.workspace.sync()
        secondary = key(polib.POEntry(msgctxt='secondary', msgid='Save'))
        target.find('Save', msgctxt='secondary').msgstr = 'Guardar'
        self.client.download.return_value = downloads(str(target), str(english))
        state = self.fix([dict(SAVE, keys=[entry_key('dialog'), secondary])])
        self.assertEqual([item['key'] for item in self.workspace.work['entries']], [entry_key('dialog')])
        self.assertIn('Selected strings left out because they changed since the consistency check (1).', state['workspace']['warnings'])

    def test_large_rendering_can_page_to_the_remaining_strings(self):
        english, target = (polib.pofile(catalog(translated)) for translated in (False, True))
        for index in range(101):
            for po, value in ((english, 'Save'), (target, 'Salvar')):
                po.append(polib.POEntry(msgctxt=f'additional-{index}', msgid='Save', msgstr=value))
        self.client.download.return_value = downloads(str(target), str(english))
        self.workspace.sync()
        group = self.workspace.consistency()['groups'][0]
        rendering = next(item for item in group['renderings'] if item['text'] == 'Salvar')
        self.assertEqual((len(rendering['entries']), rendering['count']), (100, 102))
        page = self.workspace.consistency({'group': group['id'], 'rendering': 'Salvar', 'offset': 100})
        self.assertEqual([item['context'] for item in page['entries']], ['additional-99', 'additional-100'])
        selected = page['entries'][0]['key']
        self.fix([dict(SAVE, keys=[selected])])
        self.assertEqual([item['key'] for item in self.workspace.work['entries']], [selected])

    def test_agent_observations_name_entries_by_context_and_english_and_unconfirmed_ones_are_left_out(self):
        self.observe(self.competitor_observations() + [{'term': 'competitor', 'rendering': 'jugador', 'context': 'sign', 'source': 'Each competitor signs.'}, {'term': 'competitor', 'rendering': 'competidor', 'context': 'missing', 'source': 'Nothing'}, 'junk'])
        result = self.workspace.consistency()
        term = next(group for group in result['groups'] if group['kind'] == 'term')
        self.assertEqual((term['source'], term['glossary'], sorted(item['text'] for item in term['renderings'])), ('competitor', False, ['competidor', 'concursante', 'participante']))
        self.assertEqual((result['loaded'], result['discarded']), (True, 3))

    def test_observations_written_for_another_session_are_ignored_and_reported(self):
        self.observe(self.competitor_observations(), session_id='20260101T000000Z-00000000')
        result = self.workspace.consistency()
        self.assertEqual(([group['kind'] for group in result['groups']], result['loaded'], result['ignored']), (['repeat'], False, True))
        (self.workspace.directory(self.workspace.active_id) / 'observations.json').write_text('not json')
        self.assertTrue(self.workspace.consistency()['ignored'])

    def test_the_analysis_reads_the_session_files_without_any_download(self):
        calls = self.client.download.call_count
        self.workspace.consistency()
        self.assertEqual(self.client.download.call_count, calls)

    def test_a_translation_left_unticked_stays_out_even_when_other_wording_is_ticked(self):
        self.fix([dict(COMPETITOR, replace=['participante', None])])
        self.assertEqual([item['context'] for item in self.workspace.work['entries']], ['ask'])

    def test_a_string_the_reviewer_unticked_is_left_out(self):
        self.fix([dict(COMPETITOR, skip=[entry_key('ask')])])
        self.assertEqual([item['context'] for item in self.workspace.work['entries']], ['wait'])

    def test_the_analysis_lists_the_strings_of_each_translation_with_their_surroundings(self):
        save = self.workspace.consistency()['groups'][0]
        self.assertEqual([(item['text'], [entry['context'] for entry in item['entries']]) for item in save['renderings']], [('Guardar', ['menu', 'toolbar']), ('Salvar', ['dialog'])])
        dialog = save['renderings'][1]['entries'][0]
        self.assertEqual((dialog['source'], dialog['target'], dialog['comment']), (['Save'], ['Salvar'], 'Button of the dialog'))
        self.assertEqual(([other['target'] for other in dialog['before']], [other['source'] for other in dialog['after']]), (['Guardar'], ['Save', 'Each competitor signs.']))
        self.assertEqual(save['renderings'][0]['entries'][0]['before'], [])

    def test_a_replaced_translation_inside_the_kept_one_queues_only_the_strings_that_use_it_alone(self):
        self.fix([DELEGATE])
        self.assertEqual({item['context']: item['fix'] for item in self.workspace.work['entries']}, {'present': ['Hay un delegado de la WCA presente.']})
        self.assertIn({'source': ['Delegate'], 'preferred': ['delegado de la WCA'], 'forbidden': []}, self.workspace.glossaries.snapshot('es_419')['entries'])

    def test_the_glossary_is_untouched_when_a_choice_queues_nothing(self):
        with self.assertRaisesRegex(ReviewError, 'Nothing to review'):
            self.fix([dict(COMPETITOR, replace=[None])])
        with self.assertRaisesRegex(ReviewError, 'Nothing to review'):
            self.fix([dict(COMPETITOR, id=group_id('term', 'cube'), term='cube')])
        self.assertEqual(self.workspace.glossaries.snapshot('es_419')['entries'], [])
        self.assertEqual(len(self.workspace.sessions()), 1)

    def test_a_justified_term_is_remembered_for_the_same_choice(self):
        self.fix([COMPETITOR])
        self.workspace.fix_proposals()
        self.workspace.not_problem(entry_key('ask'), 0)
        self.fix([COMPETITOR])
        self.assertEqual([item['context'] for item in self.workspace.work['entries']], ['wait'])

    def test_a_chosen_term_enters_the_glossary_and_its_other_translations_are_replaced_one_by_one(self):
        self.observe(self.competitor_observations())
        self.fix([COMPETITOR])
        self.assertIn({'source': ['competitor'], 'preferred': ['competidor'], 'forbidden': ['participante', 'concursante']}, self.workspace.glossaries.snapshot('es_419')['entries'])
        fixes = {item['context']: item['fix'] for item in self.workspace.work['entries']}
        self.assertEqual(fixes, {'ask': ['Un competidor puede preguntar.'], 'wait': ['El competidor espera a %{name}.']})
        state = self.workspace.fix_proposals()
        self.assertIn('agreement', state['entries'][0]['note'])
        with self.assertRaisesRegex(ReviewError, 'no pending automatic fixes'):
            self.workspace.accept_fixes('term', 0)

    def test_a_justified_translation_is_not_queued_again_and_is_not_listed_for_weblate(self):
        self.fix([SAVE])
        self.workspace.fix_proposals()
        self.workspace.not_problem(entry_key('dialog'), 0)
        state = self.workspace.snapshot()
        self.assertTrue(state['entries'][0]['not_problem'])
        self.assertEqual(state['workspace']['dismiss_list'], [])
        with self.assertRaisesRegex(ReviewError, 'Nothing to review'):
            self.fix([SAVE])

    def test_choices_that_no_longer_match_the_download_are_ignored_with_a_warning(self):
        state = self.fix([SAVE, {'id': group_id('repeat', 'Gone'), 'keep': 'x', 'replace': ['y']}])
        self.assertEqual(state['workspace']['candidate_count'], 1)
        self.assertTrue(any(warning.startswith('1 consistency choices') for warning in state['workspace']['warnings']))
        with self.assertRaisesRegex(ReviewError, 'Nothing to review'):
            self.fix('junk')

    def test_a_choice_cannot_rename_the_term_of_another_group(self):
        self.fix([dict(SAVE, term='competitor')])
        self.assertEqual(self.workspace.glossaries.snapshot('es_419')['entries'], [])


if __name__ == '__main__':
    unittest.main()
