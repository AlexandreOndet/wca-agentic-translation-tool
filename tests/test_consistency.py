from pathlib import Path
import sys
import unittest

import polib
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
from consistency import groups, problems, repeats, same_family, substitute, term_groups, verified, chosen_terms
from core import Catalog


def catalogs(*rows):
    """Each row is (context, English, translation, *flags). A tuple English and a list translation make a plural entry."""
    english, target = polib.POFile(), polib.POFile()
    for po in english, target:
        po.metadata = {'Content-Type': 'text/plain; charset=UTF-8', 'Plural-Forms': 'nplurals=2; plural=(n > 1);'}
    for context, source, value, *flags in rows:
        if isinstance(source, tuple):
            fields = dict(msgctxt=context, msgid=source[0], msgid_plural=source[1])
            english.append(polib.POEntry(**fields, msgstr_plural=dict(enumerate(source))))
            target.append(polib.POEntry(**fields, msgstr_plural=dict(enumerate(value)), flags=flags))
        else:
            english.append(polib.POEntry(msgctxt=context, msgid=source, msgstr=source))
            target.append(polib.POEntry(msgctxt=context, msgid=source, msgstr=value, flags=flags))
    english, target = Catalog(str(english)), Catalog(str(target))
    return english, target, {entry.msgctxt: key for key, entry in target.by_key.items()}


def summary(found):
    """Each group as (source, [(rendering text, status, [entry contexts])])."""
    return [(g['source'], [(r['text'], r['status'], [e['context'] for e in r['entries']]) for r in g['renderings']]) for g in found]


COMPETITOR = {'source': ['competitor'], 'preferred': ['Teilnehmer', 'Teilnehmerin'], 'forbidden': ['Wettkämpfer']}
DELEGATE = {'source': ['Delegate'], 'preferred': ['délégué'], 'forbidden': ['représentant']}
WCA_DELEGATE = {'source': ['WCA Delegate'], 'preferred': ['délégué de la WCA'], 'forbidden': []}


class RepeatTests(unittest.TestCase):
    ROWS = [
        ('a', 'Competitions', 'Compétitions'),
        ('b', 'Competitions', 'Championnats'),
        ('c', 'Competitions', 'Compétitions'),
        ('plural', ('Competitions', 'Competitions list'), ['Concours', 'Listes']),
        ('fuzzy', 'Competitions', 'Concours', 'fuzzy'),
        ('d', 'Results', 'Résultats'),
        ('e', 'Results', 'Résultats'),
    ]

    def test_shared_english_with_two_translations(self):
        english, target, _ = catalogs(*self.ROWS)
        self.assertEqual(summary(repeats(english, target)), [('Competitions', [('Compétitions', None, ['a', 'c']), ('Championnats', None, ['b'])])])

    def test_ids_are_stable_across_downloads(self):
        first, second = repeats(*catalogs(*self.ROWS)[:2]), repeats(*catalogs(*reversed(self.ROWS))[:2])
        self.assertEqual([g['id'] for g in first], [g['id'] for g in second])
        self.assertEqual(first[0]['kind'], 'repeat')
        self.assertFalse(first[0]['glossary'])


class TermGroupTests(unittest.TestCase):
    def test_glossary_buckets(self):
        english, target, _ = catalogs(
            ('e1', 'The competitor', 'Der Teilnehmer'),
            ('e2', 'A competitor', 'Eine Teilnehmerin'),
            ('e3', 'Competitor list', 'Liste der Wettkämpfer'),
            ('e4', 'Each competitor', 'Jede Person'),
            ('e5', 'Competitors', 'Teilnehmer und Wettkämpfer'),
            ('tag', '<a href="/competitor">Profile</a>', '<a href="/competitor">Wettkämpfer</a>'),
            ('placeholder', '%{competitor} won', '%{competitor} hat gewonnen'),
        )
        found = term_groups(english, target, [COMPETITOR])
        self.assertEqual(summary(found), [('competitor', [
            ('Teilnehmer', 'preferred', ['e1', 'e2']), ('Wettkämpfer', 'forbidden', ['e3', 'e5']), (None, None, ['e4'])])])
        self.assertTrue(found[0]['glossary'])

    def test_no_group_when_every_string_uses_the_preferred_term(self):
        english, target, _ = catalogs(('a', 'The competitor', 'Der Teilnehmer'), ('b', 'Each competitor', 'Jede Person'))
        self.assertEqual(term_groups(english, target, [COMPETITOR]), [])

    def test_specific_phrase_wins_over_broader_term(self):
        english, target, _ = catalogs(
            ('phrase', 'Contact a WCA Delegate', 'Contactez un représentant de la WCA'),
            ('broad', 'Delegate report', 'Rapport du représentant'),
        )
        self.assertEqual(summary(term_groups(english, target, [WCA_DELEGATE, DELEGATE])),
                         [('Delegate', [('représentant', 'forbidden', ['broad'])])])


class DiscoveredTermTests(unittest.TestCase):
    def setUp(self):
        self.english, self.target, self.keys = catalogs(
            ('s1', 'Scramble 1', 'Mélange 1'),
            ('s2', 'New scramble', 'Nouveau brouillage'),
            ('s3', 'Scramble program', 'Programme de mélange'),
            ('s4', 'Scramble count', 'Nombre de séquences'),
            ('c1', 'Competitions', 'Compétitions'),
            ('c2', 'Upcoming competition', 'Championnat à venir'),
        )

    def observe(self, term, rendering, context):
        return {'term': term, 'rendering': rendering, 'key': self.keys[context]}

    def test_terms_with_two_renderings_become_groups(self):
        glossary = [{'source': ['competition'], 'preferred': ['compétition', 'compétitions'], 'forbidden': []}]
        result = groups(self.english, self.target, glossary, [
            self.observe('scramble', 'mélange', 's1'), self.observe('Scramble', 'brouillage', 's2'),
            self.observe('program', 'programme', 's3'),
            self.observe('Competitions', 'Compétitions', 'c1'), self.observe('competition', 'Championnat', 'c2'),
        ])
        self.assertEqual(result['discarded'], 0)
        self.assertEqual(summary(result['groups']), [('scramble', [
            ('mélange', None, ['s1', 's3']), ('brouillage', None, ['s2']), (None, None, ['s4'])])])
        self.assertFalse(result['groups'][0]['glossary'])

    def test_verified_drops_junk(self):
        good = self.observe('scramble', 'mélange', 's1')
        junk = ['text', None, ['scramble'], dict(good, term=1), dict(good, key=['x']), dict(good, term='x' * 201), dict(good, rendering=''),
                dict(good, key='0' * 64), dict(good, term='competition'), dict(good, rendering='brouillage'), {'term': 'scramble'}]
        self.assertEqual(verified(junk + [good], self.english, self.target), ([good], len(junk)))
        self.assertEqual(verified('nope', self.english, self.target), ([], 1))
        self.assertEqual(verified({'term': 'x'}, self.english, self.target), ([], 1))

    def test_verified_caps_the_number_of_observations(self):
        kept, discarded = verified([self.observe('scramble', 'mélange', 's1')] * 2001, self.english, self.target)
        self.assertEqual((len(kept), discarded), (2000, 1))


class SubstituteTests(unittest.TestCase):
    CASES = [
        ('Le Délégué et le délégué', 'délégué', 'représentant', 'Le représentant et le représentant'),
        ('Délégué présent. Délégué absent\nDélégué ?', 'délégué', 'représentant', 'Représentant présent. Représentant absent\nReprésentant ?'),
        ('Record Mondial battu', 'mondial', 'du monde', 'Record du monde battu'),
        ('Une déléguée', 'délégué', 'représentant', 'Une déléguée'),
        ('Le Représentant arrive', 'représentant', 'délégué', 'Le délégué arrive'),
        ('le représentant de la wca', 'wca', 'WCA', 'le représentant de la WCA'),
        ("<a title='délégué'>délégué</a> %{délégué}", 'délégué', 'représentant', "<a title='délégué'>représentant</a> %{délégué}"),
        ('Die Wettkämpfer und Wettkämpferinnen', 'Wettkämpfer', 'Teilnehmer', 'Die Teilnehmer und Wettkämpferinnen'),
        # Japanese does not separate words, so glossary.contains() and substitute() both see a term only next to punctuation or a space.
        ('「大会」と大会記録', '大会', '競技会', '「競技会」と大会記録'),
        ('खेल और खेलों में भाग', 'खेल', 'स्पर्धा', 'स्पर्धा और खेलों में भाग'),
        ('Resolver el dodecaedro rápido', 'dodecaedro', 'Megaminx', 'Resolver el Megaminx rápido'),
        ('Contacta a tu WCA Delegate hoy', 'WCA Delegate', 'delegado de la WCA', 'Contacta a tu delegado de la WCA hoy'),
    ]

    def test_cases(self):
        for text, old, new, expected in self.CASES:
            with self.subTest(text=text):
                self.assertEqual(substitute(text, old, new), expected)


class ProblemTests(unittest.TestCase):
    def setUp(self):
        english, target, self.keys = catalogs(
            ('p1', ('One competitor', '%{count} competitors'), ['Ein Wettkämpfer', '%{count} Wettkämpfer']),
            ('p2', 'The competitor', 'Der Teilnehmer'),
            ('p3', 'Each competitor', 'Jede Person'),
            ('p4', 'Competitor list', 'Liste der Wettkämpfer'),
            ('p5', 'Competitor list', 'Teilnehmerliste'),
            ('h1', 'Hello %{name}', 'Hallo %{name}'),
            ('h2', 'Hello %{name}', 'Hallo'),
        )
        self.found = groups(english, target, [COMPETITOR])['groups']
        self.ids = {g['source']: g['id'] for g in self.found}

    def run_choices(self, *choices):
        result = problems(self.found, list(choices))
        by_context = {context: result['problems'].get(key) for context, key in self.keys.items()}
        return {context: fields for context, fields in by_context.items() if fields}, result['unknown']

    def details(self, fields):
        return [(p['code'], p['detail']) for p in fields['problems']]

    def test_term_substitution_in_every_form_and_no_fix_for_other_wording(self):
        found, unknown = self.run_choices({'id': self.ids['competitor'], 'keep': 'Teilnehmer', 'replace': ['Wettkämpfer', None, 'Teilnehmer']})
        self.assertEqual(unknown, 0)
        self.assertEqual(sorted(found), ['p1', 'p3', 'p4', 'p5'])
        self.assertEqual(found['p1'], {'problems': [{'code': 'term', 'name': 'Inconsistent term',
                                                    'description': 'This string renders a term in a way the reviewer chose to replace.',
                                                    'detail': 'Wettkämpfer → Teilnehmer'}], 'fix': ['Ein Teilnehmer', '%{count} Teilnehmer']})
        self.assertEqual(found['p4']['fix'], ['Liste der Teilnehmer'])
        self.assertEqual(self.details(found['p3']), [('term', 'competitor → Teilnehmer')])
        self.assertNotIn('fix', found['p3'])

    def test_repeat_fix_is_the_kept_translation(self):
        found, _ = self.run_choices({'id': self.ids['Competitor list'], 'keep': 'Teilnehmerliste', 'replace': ['Liste der Wettkämpfer', 'Teilnehmerliste']})
        self.assertEqual(found, {'p4': {'problems': [{'code': 'repeat', 'name': 'Inconsistent translation',
                                                      'description': 'The same English text has another translation elsewhere, and the reviewer chose which one to keep.',
                                                      'detail': 'Liste der Wettkämpfer → Teilnehmerliste'}], 'fix': ['Teilnehmerliste']}})

    def test_conflicting_problems_give_no_fix(self):
        found, _ = self.run_choices(
            {'id': self.ids['Competitor list'], 'keep': 'Teilnehmerliste', 'replace': ['Liste der Wettkämpfer']},
            {'id': self.ids['competitor'], 'keep': 'Teilnehmer', 'replace': ['Wettkämpfer']})
        self.assertEqual(self.details(found['p4']), [('repeat', 'Liste der Wettkämpfer → Teilnehmerliste'), ('term', 'Wettkämpfer → Teilnehmer')])
        self.assertNotIn('fix', found['p4'])
        self.assertIn('fix', found['p1'])

    def test_fix_that_changes_a_placeholder_is_dropped(self):
        found, _ = self.run_choices(
            {'id': self.ids['Hello %{name}'], 'keep': 'Hallo', 'replace': ['Hallo %{name}']},
            {'id': self.ids['competitor'], 'keep': '%{name}', 'replace': ['Wettkämpfer']})
        self.assertEqual(self.details(found['h1']), [('repeat', 'Hallo %{name} → Hallo')])
        self.assertNotIn('fix', found['h1'])
        self.assertNotIn('fix', found['p4'])

    def test_repeated_choice_gives_one_problem(self):
        choice = {'id': self.ids['competitor'], 'keep': 'Teilnehmer', 'replace': ['Wettkämpfer']}
        found, _ = self.run_choices(choice, choice)
        self.assertEqual(len(found['p1']['problems']), 1)
        self.assertEqual(found['p1']['fix'], ['Ein Teilnehmer', '%{count} Teilnehmer'])

    def test_unknown_and_malformed_choices_are_counted(self):
        term = self.ids['competitor']
        found, unknown = self.run_choices(
            'x', None, {'id': 5}, {'id': ['x']}, {'id': 'missing', 'keep': 'Teilnehmer', 'replace': []},
            {'id': term, 'keep': '', 'replace': ['Wettkämpfer']}, {'id': term, 'keep': 'x' * 201, 'replace': ['Wettkämpfer']},
            {'id': term, 'keep': 'Teilnehmer', 'replace': 'Wettkämpfer'}, {'id': term, 'keep': 'Teilnehmer', 'replace': [{'x': 1}]},
            {'id': self.ids['Competitor list'], 'keep': 'Liste', 'replace': ['Liste der Wettkämpfer']})
        self.assertEqual((found, unknown), ({}, 10))
        self.assertEqual(problems(self.found, {'id': term}), {'problems': {}, 'applied': [], 'unknown': 1})
        self.assertEqual(self.run_choices({'id': term, 'keep': 'Teil\tnehmer', 'replace': ['Wettkämpfer']}), ({}, 1))

    def test_a_replaced_rendering_can_get_its_own_wording_instead_of_the_kept_translation(self):
        english, target, keys = catalogs(('r1', 'World record', 'Record Mondial'), ('r2', 'Records of the world', 'Records du monde'), ('r3', 'A world champion', 'Un champion mondial'))
        term = {'source': ['world'], 'preferred': ['monde', 'mondial'], 'forbidden': []}
        found = groups(english, target, [], chosen=[term])['groups']
        result = problems(found, [{'id': found[0]['id'], 'keep': 'monde', 'replace': ['mondial'], 'with': {'mondial': 'du monde', 'junk': 5}}])
        self.assertEqual({key: (fields['problems'][0]['detail'], fields.get('fix')) for key, fields in result['problems'].items()},
                         {keys['r1']: ('mondial → du monde', ['Record du monde']), keys['r3']: ('mondial → du monde', ['Un champion du monde'])})

    def test_the_preferred_rendering_of_a_glossary_term_is_never_replaced(self):
        found, unknown = self.run_choices({'id': self.ids['competitor'], 'keep': 'Person', 'replace': ['Teilnehmer']})
        self.assertEqual((found, unknown), ({}, 0))

    def test_a_plural_entry_with_another_inflection_gets_no_half_replaced_fix(self):
        english, target, keys = catalogs(('s1', ('One scramble', '%{count} scrambles'), ['%{count} revuelto', '%{count} revueltos']), ('s2', 'A scramble', 'Una mezcla'))
        term = {'source': ['scramble', 'scrambles'], 'preferred': ['mezcla', 'revuelto'], 'forbidden': []}
        found = groups(english, target, [], chosen=[term])['groups']
        result = problems(found, [{'id': found[0]['id'], 'keep': 'mezcla', 'replace': ['revuelto']}])
        self.assertEqual([(p['code'], p['detail']) for p in result['problems'][keys['s1']]['problems']], [('term', 'revuelto → mezcla')])
        self.assertNotIn('fix', result['problems'][keys['s1']])
        self.assertEqual([(item['kind'], item['source'], item['glossary']) for item in result['applied']], [('term', 'scramble', False)])


class ContainedRenderingTests(unittest.TestCase):
    def setUp(self):
        self.english, self.target, self.keys = catalogs(
            ('d1', 'The Delegate decides.', 'El delegado de la WCA decide.'),
            ('d2', 'A Delegate is present.', 'Hay un delegado presente.'),
            ('d3', 'Ask your Delegate.', 'Pregunta a tu delegado de la WCA.'))

    def buckets(self, found):
        return {item['text']: sorted(self.contexts(item)) for item in found['renderings']}

    def contexts(self, item):
        return [entry['context'] for entry in item['entries']]

    def test_a_string_using_the_longer_rendering_is_not_counted_for_the_shorter_one(self):
        term = {'source': ['Delegate'], 'preferred': ['delegado', 'delegado de la WCA'], 'forbidden': []}
        found = groups(self.english, self.target, [], chosen=[term])['groups'][0]
        self.assertEqual(self.buckets(found), {'delegado de la WCA': ['d1', 'd3'], 'delegado': ['d2']})
        result = problems([found], [{'id': found['id'], 'keep': 'delegado de la WCA', 'replace': ['delegado']}])
        self.assertEqual({key: fields.get('fix') for key, fields in result['problems'].items()}, {self.keys['d2']: ['Hay un delegado de la WCA presente.']})

    def test_replacement_keeps_the_longer_phrase_in_a_mixed_string(self):
        english, target, keys = catalogs(('mixed', 'A Delegate is present.', 'Hay un delegado junto al delegado de la WCA.'))
        glossary = [{'source': ['Delegate'], 'preferred': ['delegado de la WCA'], 'forbidden': ['delegado']}]
        found = groups(english, target, glossary)['groups'][0]
        choice = {'id': found['id'], 'keep': 'delegado de la WCA', 'replace': ['delegado']}
        result = problems([found], [choice])
        self.assertEqual(result['problems'][keys['mixed']]['fix'],
                         ['Hay un delegado de la WCA junto al delegado de la WCA.'])

    def test_a_forbidden_word_inside_the_preferred_phrase_is_not_a_forbidden_use(self):
        glossary = [{'source': ['Delegate'], 'preferred': ['delegado de la WCA'], 'forbidden': ['delegado']}]
        found = groups(self.english, self.target, glossary)['groups'][0]
        self.assertEqual((self.buckets(found), found['preferred']), ({'delegado de la WCA': ['d1', 'd3'], 'delegado': ['d2']}, ['delegado de la WCA']))


class FamilyTests(unittest.TestCase):
    def test_endings_of_one_or_two_letters_make_one_family_and_other_differences_do_not(self):
        for first, second, expected in [
                ('mondial', 'mondiaux', True), ('Inscrit', 'inscrites', True), ('le délégué', 'les délégués', True), ('Teilnehmer', 'Teilnehmerin', True),
                ('delegado', 'delegadas', True), ('monde', 'mondial', False), ('essai', 'tentative', False), ('compétition', 'compétiteur', False),
                ('feuille de temps', 'feuille', False), ('', 'x', False)]:
            with self.subTest(first=first, second=second):
                self.assertEqual(same_family(first, second), expected)

    def test_forms_reported_by_the_agent_are_one_rendering_and_a_single_family_is_no_group(self):
        english, target, keys = catalogs(('w1', 'World rank', 'Rang mondial'), ('w2', 'World ranks', 'Rangs mondiaux'), ('w3', 'World record', 'Record du monde'), ('w4', 'The world final', 'La finale mondiale'))
        forms = {'source': ['world'], 'preferred': ['mondial', 'mondiaux', 'mondiale'], 'forbidden': []}
        self.assertEqual(groups(english, target, [], chosen=[forms])['groups'], [])
        found = groups(english, target, [], chosen=[dict(forms, preferred=['mondial', 'monde', 'mondiaux', 'mondiale'])])['groups'][0]
        self.assertEqual([(item['text'], item['forms'], len(item['entries'])) for item in found['renderings']], [('mondial', ['mondial', 'mondiaux', 'mondiale'], 3), ('monde', ['monde'], 1)])
        result = problems([found], [{'id': found['id'], 'keep': 'monde', 'replace': ['mondial'], 'with': {'mondial': 'du monde'}, 'skip': [keys['w4'], 5]}])
        self.assertEqual({key: fields.get('fix') for key, fields in result['problems'].items()}, {keys['w1']: ['Rang du monde'], keys['w2']: ['Rangs du monde']})

    def test_a_repeated_text_whose_translations_differ_only_by_an_ending_is_marked(self):
        english, target, _ = catalogs(('a', 'Registered', 'Inscrit'), ('b', 'Registered', 'Inscrite'), ('c', 'New', 'Créer'), ('d', 'New', 'Nouveau'))
        self.assertEqual({found['source']: found['inflection'] for found in repeats(english, target)}, {'Registered': True, 'New': False})


class ChosenTermTests(unittest.TestCase):
    def test_only_well_formed_terms_unknown_to_the_glossary_are_kept(self):
        choices = [{'term': 'scramble', 'renderings': ['mezcla', 'revuelto', 5, 'x' * 201, 'bad\nline']}, {'term': 'competitor', 'renderings': ['Person']},
                   {'term': '', 'renderings': ['x']}, {'term': 'cube', 'renderings': 'cubo'}, 'junk', None]
        self.assertEqual(chosen_terms(choices, [COMPETITOR]), [{'source': ['scramble'], 'preferred': ['mezcla', 'revuelto'], 'forbidden': []}])
        self.assertEqual(chosen_terms('junk', []), [])


if __name__ == '__main__':
    unittest.main()
