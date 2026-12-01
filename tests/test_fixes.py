from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
from fixes import CHECKS, FIXERS, fix

NBSP, NNBSP = '\u00a0', '\u202f'
LINK = "<a href='https://example.org/a?b=1'>le règlement</a>"

# (codes, English forms, translation forms, language, expected fix or None)
CASES = [
    (['begin_space'], [' Hello'], ['Bonjour'], 'fr', [' Bonjour']),
    (['begin_space'], [' Hello'], [' Bonjour'], 'fr', None),
    (['end_space'], ['First name '], ['Vorname'], 'de', ['Vorname ']),
    (['end_space'], ['First name '], ['Vorname '], 'de', None),
    (['begin_newline', 'end_newline'], ['\nHello world'], ['Hallo Welt\n'], 'de', ['\nHallo Welt']),
    (['begin_newline'], ['\nHello world'], ['\nHallo Welt'], 'de', None),
    (['end_newline', 'newline-count'], ['Hello world\n'], ['Hallo Welt'], 'de', ['Hallo Welt\n']),
    (['newline-count'], ['Hello\nworld'], ['Hallo Welt'], 'de', None),
    (['end_newline'], ['Hello world\n'], ['Hallo Welt\n'], 'de', None),
    (['begin_newline'], ['\nHello world'], ['Hallo\nWelt'], 'de', None),
    (['double_space'], ['Your results were saved.'], ['Tus resultados  fueron guardados.'], 'es_419', ['Tus resultados fueron guardados.']),
    (['double_space'], ['Your  results'], ['Tus  resultados'], 'es_419', None),
    (['double_space'], ['Website \u00a0 | \u00a0 Contact'], ['Site web    |   Contact'], 'fr', None),
    (['punctuation_spacing'], ['Set `name: value`.'], ['Définissez `name: value`.'], 'fr', None),
    (['punctuation_spacing'], ['Set <code>name: value</code>.'], ['Définissez <code>name: value</code>.'], 'fr', None),
    (['double_space'], ['Pattern: `a b`'], ['Patrón: `a  b`'], 'es_419', None),
    (['double_space'], ['First line\nSecond line'], ['Primera línea  \nSegunda línea'], 'es_419', None),
    (['end_exclamation'], ['Welcome'], ['¡Bienvenido!'], 'es_419', None),
    (['end_question'], ['Tell us why'], ['¿Nos dices por qué?'], 'es', None),
    (['end_stop'], ['Starts at 9 AM'], ['Empieza a las 9 a. m.'], 'es_419', None),
    (['end_stop'], ['United States'], ['EE. UU.'], 'es_419', None),
    (['end_stop'], ['Rubik and others'], ['Rubik usw.'], 'de', None),
    (['end_stop'], ['Software of the WCA'], ['Logiciels de la WCA.'], 'fr', ['Logiciels de la WCA']),
    (['end_stop'], ['Your results were saved.'], ['Ihre Ergebnisse wurden gespeichert '], 'de', None),
    (['end_semicolon'], ['First item;'], ['Πρώτο στοιχείο'], 'el', None),
    (['zero-width-space'], ['Hello world'], ['สวัสดี\u200bชาวโลก'], 'th', None),
    (['zero-width-space'], ['Hello world'], ['Hallo\u200b Welt'], 'de', ['Hallo Welt']),
    (['zero-width-space'], ['Hello world'], ['សួ\u200bស្តី'], 'km', None),
    (['kashida'], ['Welcome'], ['م\u0640\u0640رحبا'], 'ar', ['مرحبا']),
    (['kashida'], ['Welcome'], ['مرحبا'], 'ar', None),
    (['end_stop'], ['Your results were saved.'], ['Ihre Ergebnisse wurden gespeichert'], 'de', ['Ihre Ergebnisse wurden gespeichert.']),
    (['end_stop'], ['Save changes'], ['Enregistrer les modifications.'], 'fr', ['Enregistrer les modifications']),
    (['end_stop'], ['Your results were saved.'], ['結果が保存されました'], 'ja', ['結果が保存されました。']),
    (['end_stop'], ['Your results were saved.'], ['结果已保存'], 'zh_Hans', ['结果已保存。']),
    (['end_stop'], ['Your results were saved.'], ['आपके परिणाम सहेजे गए'], 'hi', ['आपके परिणाम सहेजे गए।']),
    (['end_stop'], ['Your results were saved.'], ['结果已保存。'], 'zh_Hans', None),
    (['end_stop'], ['Your results were saved.'], ['உங்கள் முடிவுகள் சேமிக்கப்பட்டன'], 'ta', None),
    (['end_stop'], ['Loading...'], ['Chargement'], 'fr', None),
    (['end_stop'], ['See https://example.org/a.'], ['Voir https://example.org/a'], 'fr', None),
    (['end_colon'], ['Results:'], ['Résultats'], 'fr', ['Résultats' + NBSP + ':']),
    (['end_colon'], ['Results:'], ['Résultats'], 'fr_CA', ['Résultats' + NBSP + ':']),
    (['end_colon', 'end_stop'], ['Results:'], ['結果'], 'ja', ['結果：']),
    (['end_colon'], ['Results:'], ['Résultats :'], 'fr', None),
    (['end_question'], ['Are you ready?'], ['Êtes-vous prêt'], 'fr', ['Êtes-vous prêt' + NNBSP + '?']),
    (['end_question'], ['Are you ready?'], ['Είστε έτοιμοι'], 'el', ['Είστε έτοιμοι;']),
    (['end_question'], ['Are you ready?'], ['هل أنت مستعد'], 'ar', ['هل أنت مستعد؟']),
    (['end_question'], ['Are you ready?'], ['你准备好了吗'], 'zh_Hans', ['你准备好了吗？']),
    (['end_question'], ['Are you ready?'], ['¿Estás listo'], 'es_419', ['¿Estás listo?']),
    (['end_question'], ['Are you ready?'], ['Estás listo'], 'es_419', None),
    (['end_question'], ['Are you ready?'], ['Είστε έτοιμοι;'], 'el', None),
    (['end_exclamation'], ['Welcome!'], ['Bienvenue'], 'fr', ['Bienvenue' + NNBSP + '!']),
    (['end_exclamation'], ['Welcome!'], ['Bienvenue'], 'fr_CA', ['Bienvenue!']),
    (['end_exclamation'], ['Welcome!'], ['Willkommen'], 'de', ['Willkommen!']),
    (['end_exclamation'], ['Welcome'], ['Bienvenue !'], 'fr', ['Bienvenue']),
    (['end_exclamation'], ['Go'], ['!'], 'de', None),
    (['end_exclamation'], ['Welcome!'], ['Willkommen!'], 'de', None),
    (['end_interrobang'], ['Really?!'], ['Wirklich'], 'de', ['Wirklich?!']),
    (['end_interrobang'], ['Really?!'], ['Wirklich?!'], 'de', None),
    (['end_ellipsis'], ['Loading…'], ['Wird geladen'], 'de', ['Wird geladen…']),
    (['end_ellipsis'], ['Loading…'], ['加载中'], 'zh_Hans', None),
    (['end_ellipsis'], ['Loading...'], ['Wird geladen…'], 'de', None),
    (['end_semicolon'], ['First item;'], ['Erster Punkt'], 'de', ['Erster Punkt;']),
    (['end_semicolon'], ['First item;'], ['البند الأول'], 'ar', None),
    (['end_semicolon'], ['First item;'], ['Erster Punkt;'], 'de', None),
    (['punctuation_spacing'], ['Welcome! Before you can compete'], ['Bienvenue! Avant de participer'], 'fr', ['Bienvenue' + NNBSP + '! Avant de participer']),
    (['punctuation_spacing'], ['Version: April 1, 2026'], ['Version: 1er avril 2026'], 'fr', ['Version' + NBSP + ': 1er avril 2026']),
    (['punctuation_spacing'], ['Welcome! Before you can compete'], ['Bienvenue ! Avant de participer'], 'fr', None),
    (['punctuation_spacing'], ['Welcome! Before you can compete'], ['Bienvenue! Avant de participer'], 'fr_CA', None),
    (['punctuation_spacing'], ['See https://example.org/a?b=1 at 12:30'], ['Voir https://example.org/a?b=1 à 12:30'], 'fr', None),
    (['punctuation_spacing'], ['Welcome! Before'], ['Bienvenue&nbsp;! Avant'], 'fr', None),
    (['punctuation_spacing'], ['Welcome! Before'], ['Bienvenue! Avant&nbsp;de participer'], 'fr', ['Bienvenue' + NNBSP + '! Avant&nbsp;de participer']),
    (['punctuation_spacing'], ['! Warning: read this'], ['! Attention: lisez ceci'], 'fr', None),
    (['punctuation_spacing'], ['Welcome %{name}! See the rules.'], ['Bienvenue %{name}! Voir ' + LINK + '.'], 'fr',
     ['Bienvenue %{name}' + NNBSP + '! Voir ' + LINK + '.']),
    (['punctuation_spacing'], ["See <a title='Hi! there'>this</a>"], ["Voir <a title='Salut! toi'>ceci</a>"], 'fr', None),
    (['end_stop', 'same'], ['Your results were saved.'], ['Ihre Ergebnisse wurden gespeichert'], 'de', None),
    (['other'], ['Hello'], ['Bonjour'], 'fr', None),
    ([], ['Hello'], ['Bonjour'], 'fr', None),
    (['end_exclamation'], ['%{count} result saved!', '%{count} results saved!'],
     ['%{count} résultat enregistré', '%{count} résultats enregistrés !', '%{count} de résultats enregistrés'], 'fr',
     ['%{count} résultat enregistré' + NNBSP + '!', '%{count} résultats enregistrés !', '%{count} de résultats enregistrés' + NNBSP + '!']),
    (['end_stop'], ['%{count} result saved', '%{count} results saved.'], ['%{count} Ergebnis gespeichert', '%{count} Ergebnisse gespeichert'], 'de', None),
]


class FixTests(unittest.TestCase):
    def test_cases(self):
        for codes, sources, values, language, expected in CASES:
            with self.subTest(codes=codes, values=values, language=language):
                self.assertEqual(fix(codes, sources, values, language), expected)

    def test_every_mechanical_check_is_known(self):
        self.assertLessEqual(FIXERS.keys(), CHECKS.keys())
        self.assertIn('other', CHECKS)

    def test_every_mechanical_check_has_a_fixed_and_a_passing_case(self):
        fixed = {code for codes, *_, expected in CASES if expected and len(codes) == 1 for code in codes}
        passing = {code for codes, *_, expected in CASES if expected is None and len(codes) == 1 for code in codes}
        self.assertEqual(fixed | {'begin_newline', 'end_newline'}, set(FIXERS))
        self.assertLessEqual(set(FIXERS), passing)


if __name__ == '__main__':
    unittest.main()
