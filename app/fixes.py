"""Weblate's translation checks, and the fix for the checks that have only one possible correction."""
from collections import Counter
from functools import partial
import re
import unicodedata

from core import tokens, untranslatable_spans
from languages import language_code

CHECKS = {
    'accelerator': ('Accelerator key', 'Source and translation contain inconsistent accelerator keys.'),
    'angularjs_format': ('AngularJS interpolation string', 'AngularJS interpolation strings do not match source.'),
    'asciidoc-markup': ('AsciiDoc markup', 'AsciiDoc markup does not match source.'),
    'automattic_components_format': ('Automattic components formatting', 'The Automattic component placeholders do not match source.'),
    'bbcode': ('BBCode markup', 'BBCode in translation does not match source.'),
    'begin_newline': ('Starting newline', 'Source and translation do not both start with a newline.'),
    'begin_space': ('Starting spaces', 'Source and translation do not both start with the same number of spaces.'),
    'c_format': ('C format', 'C format string does not match source.'),
    'c_sharp_format': ('C# format', 'C# format string does not match source.'),
    'check_glossary': ('Does not follow glossary', 'The translation does not use the terms defined in the glossary.'),
    'double_space': ('Double space', 'Translation contains a double space.'),
    'duplicate': ('Consecutive duplicated words', 'The text contains the same word twice in a row.'),
    'end_colon': ('Mismatched colon', 'Source and translation do not both end with a colon.'),
    'end_ellipsis': ('Mismatched ellipsis', 'Source and translation do not both end with an ellipsis.'),
    'end_exclamation': ('Mismatched exclamation mark', 'Source and translation do not both end with an exclamation mark.'),
    'end_interrobang': ('Mismatched interrobang', 'Source and translation do not both end with ?! or !?.'),
    'end_newline': ('Trailing newline', 'Source and translation do not both end with a newline.'),
    'end_question': ('Mismatched question mark', 'Source and translation do not both end with a question mark.'),
    'end_semicolon': ('Mismatched semicolon', 'Source and translation do not both end with a semicolon.'),
    'end_space': ('Trailing space', 'Source and translation do not both end with a space.'),
    'end_stop': ('Mismatched full stop', 'Source and translation do not both end with a full stop.'),
    'es_format': ('ECMAScript template literals', 'ECMAScript template literals do not match source.'),
    'escaped_newline': ('Mismatched \\n', 'The translation does not have as many \\n as the source.'),
    'fluent-parts': ('Fluent parts', 'The Fluent parts of the translation do not match source.'),
    'fluent-references': ('Fluent references', 'The Fluent references of the translation do not match source.'),
    'fluent-target-inner-html': ('Fluent translation inner HTML', 'The HTML inside the Fluent translation is invalid or does not match source.'),
    'fluent-target-syntax': ('Fluent translation syntax', 'The translation has a Fluent syntax error.'),
    'i18next_interpolation': ('i18next interpolation', 'The i18next interpolation does not match source.'),
    'icu_message_format': ('ICU MessageFormat', 'The ICU MessageFormat has a syntax error or placeholders that do not match source.'),
    'inconsistent': ('Inconsistent', 'The same source text has a different translation elsewhere, or is untranslated in another component.'),
    'java_format': ('Java MessageFormat', 'Java MessageFormat string does not match source.'),
    'java_printf_format': ('Java format', 'Java format string does not match source.'),
    'javascript_format': ('JavaScript format', 'JavaScript format string does not match source.'),
    'kabyle-characters': ('Non\u2011standard characters in Kabyle', 'Use Latin Kabyle letters such as \u0263 and \u025b instead of the Greek \u03b3 and \u03b5.'),
    'kashida': ('Kashida letter used', 'The decorative kashida letters should not be used.'),
    'laravel_format': ('Laravel format', 'Laravel format string does not match source.'),
    'lua_format': ('Lua format', 'Lua format string does not match source.'),
    'max-length': ('Maximum length of translation', 'The translation is longer than the allowed length.'),
    'max-lines': ('Maximum number of lines', 'The translation has more lines than allowed.'),
    'max-size': ('Maximum size of translation', 'The rendered text is larger than allowed.'),
    'md-link': ('Markdown links', 'Markdown links do not match source.'),
    'md-reflink': ('Markdown references', 'Markdown link references do not match source.'),
    'md-syntax': ('Markdown syntax', 'Markdown syntax does not match source.'),
    'multiple_capital': ('Multiple capitals', 'The translation contains words with several misplaced capital letters.'),
    'newline-count': ('Mismatching line breaks', 'The translation does not have as many line breaks as the source.'),
    'object_pascal_format': ('Object Pascal format', 'Object Pascal format string does not match source.'),
    'objc_format': ('Objective-C format', 'Objective-C format string does not match source.'),
    'percent_placeholders': ('Percent placeholders', 'The percent placeholders do not match source.'),
    'perl_brace_format': ('Perl brace format', 'Perl brace format string does not match source.'),
    'perl_format': ('Perl format', 'Perl format string does not match source.'),
    'php_format': ('PHP format', 'PHP format string does not match source.'),
    'placeholders': ('Placeholders', 'The translation is missing some placeholders.'),
    'plurals': ('Missing plurals', 'Some plural forms are untranslated.'),
    'prohibited_initial_character': ('Prohibited initial character', 'The string starts with a character that is not allowed at the start of a CSV cell.'),
    'punctuation_spacing': ('Punctuation spacing', 'A non-breaking space is missing before : ; ! or ?.'),
    'python_brace_format': ('Python brace format', 'Python brace format string does not match source.'),
    'python_format': ('Python format', 'Python format string does not match source.'),
    'qt_format': ('Qt format', 'Qt format string does not match source.'),
    'qt_plural_format': ('Qt plural format', 'Qt plural format string does not match source.'),
    'regex': ('Regular expression', 'The translation does not match the required regular expression.'),
    'reused': ('Reused translation', 'Different source strings have the same translation.'),
    'rst-references': ('Inconsistent reStructuredText', 'The reStructuredText markup of the translation does not match source.'),
    'rst-syntax': ('reStructuredText syntax error', 'The translation has a reStructuredText syntax error.'),
    'ruby_format': ('Ruby format', 'Ruby format string does not match source.'),
    'safe-html': ('Unsafe HTML', 'The translation uses unsafe HTML markup.'),
    'safe-mdx': ('Safe MDX', 'JSX expressions in the translation do not match source.'),
    'same': ('Unchanged translation', 'Source and translation are identical.'),
    'same-plurals': ('Same plurals', 'Some plural forms are translated the same way.'),
    'save_failed': ('Saving string failed', 'The string could not be written to the translation file.'),
    'scheme_format': ('Scheme format', 'Scheme format string does not match source.'),
    'translated': ('Has been translated', 'This string had a translation in the past.'),
    'url': ('URL', 'The translation does not contain a URL.'),
    'vue_format': ('Vue I18n formatting', 'The Vue I18n formatting does not match source.'),
    'xml-chars-around-tags': ('Chars around XML tags', 'The characters next to the XML tags do not match source.'),
    'xml-invalid': ('XML syntax', 'The translation is not valid XML.'),
    'xml-tags': ('XML markup', 'XML tags in translation do not match source.'),
    'zero-width-space': ('Zero-width space', 'The translation contains an extra zero-width space.'),
    'other': ('Other check', 'Weblate reports a check that this tool does not know.'),
}

# The tables from here to CDATA decide when a check fails. They copy the tables of Weblate's own checks (weblate/checks/chars.py in the Weblate source), so that this module and Weblate agree on which text fails. Keys are base language codes such as 'fr', except where a table says otherwise.
INTERROBANGS = ('?!', '!?', '\u061f!', '!\u061f', '\uff1f\uff01', '\uff01\uff1f', '\u2048', '\u2049')
# Maps a language to the signs that end a question in that language. end_question fails unless the translation ends with those signs exactly when the English ends with "?". end_stop passes a translation that ends with them, although their last sign is a full stop.
QUESTION_WORDS = {'my': '\u1038\u104b'}
NO_FINAL_SIGN = {'th', 'jbo'}
NO_EXCLAMATION = {'hy', 'th', 'jbo'}
CJK = {'ja', 'zh', 'ko'}
# A CJK translation may end an English ":" or ";" with any of these signs, because a sentence before a list can end with a full stop.
CJK_LIST_END = ';:\uff1a.\u3002'
FULL_STOPS = {
    '': '.\u3002\u0964\u06d4\u0589\u00b7\u0df4\u17d4\u1362',
    'hy': '.\u3002\u0964\u06d4\u0589\u00b7\u0df4\u17d4:\u055d?!`',
    'hi': '.\u0964\u09f7|', 'bn': '.\u0964\u09f7|', 'or': '.\u0964\u09f7|',
    'sat': '.\u1c7e',
    'my': '.\u104b',
}
COLONS = ':\uff1a\u17d6'
QUESTION_MARKS = '?\u055e\u061f\u2e2e\uff1f\u1367\ua60f\u2cfa'
EXCLAMATION_MARKS = {'': '!\uff01\u055c\u1944\u109f\u07f9', 'my': '!\u109f'}
# For each check, maps a language to (an English ending, the endings accepted in the translation). In those languages the check fails only when the English has that ending and the translation has none of the accepted endings. A translation may end with an accepted ending when the English does not.
SOURCE_ONLY = {
    'end_colon': {'hy': (':', ':\u055d`')},
    'end_question': {'hy': ('?', '?\u055e\u0589'), 'el': ('?', '?;\u037e')},
}
# Basque may put the exclamation marks around only part of the sentence, so a translation that contains both \u00a1 and ! anywhere satisfies a final English !.
INNER_EXCLAMATION = {'eu'}
# A Greek translation ends a question with ";", so end_semicolon ignores an English question.
QUESTION_SEMICOLON = {'el'}
# Weblate does not run zero-width-space on these languages.
ZERO_WIDTH_SPACE_LANGUAGES = {'km'}
# punctuation_spacing applies to the base languages in the first set, except for the full language codes in the second set: French, but not Canadian French.
PUNCTUATION_SPACING = ({'fr'}, {'fr_CA'})
FRENCH_PUNCTUATION = ':;!?'
SPACES = ' \u00a0\u202f\u2009'
KASHIDA = '\u0640\ufcf2\ufcf3\ufcf4\ufe71\ufe77\ufe79\ufe7b\ufe7d\ufe7f'
ENTITY = re.compile(r'&(#[0-9]+|#x[0-9a-fA-F]+|[:A-Z_a-z\xC0-\xD6\xD8-\xF6\xF8-\u02ff\u0370-\u037d\u037f-\u1fff\u200c-\u200d\u2070-\u218f\u2c00-\u2fef\u3001-\ud7ff\uf900-\ufdcf\ufdf0-\ufffd\u10000-\uefffF][0-9\xB7.:A-Z_a-z\xC0-\xD6\xD8-\xF6\xF8-\u02ff\u0370-\u037d\u037f-\u1fff\u200c-\u200d\u2070-\u218f\u2c00-\u2fef\u3001-\ud7ff\uf900-\ufdcf\ufdf0-\ufffd\u10000-\uefffF\u0300-\u036f\u203f-\u2040-]*);')
CDATA = re.compile(r'<!\[CDATA\[((?:(?!<!\[CDATA\[).)*?)]]>')
MARKDOWN_CODE = re.compile(r'(?<!`)(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)')
HTML_CODE = re.compile(r'<(code|pre)\b[^>]*>[\s\S]*?</\1\s*>', re.I)

# The tables from here on decide what a fix writes. Weblate's tables only say which signs a check accepts, not which sign a language writes, so these tables hold only conventions known for certain.
# NATIVE_SIGNS maps a language to the sign a translation gains for each English final sign. A listed language gets the English sign for a sign missing from its table. A language that is not listed gets the English sign only when every letter of the translation is Latin or Cyrillic. None means the right sign is uncertain, so no fix is offered.
NATIVE_SIGNS = {
    'ja': {'.': '\u3002', ':': '\uff1a', '?': '\uff1f', '!': '\uff01', '?!': '\uff1f\uff01', '!?': '\uff01\uff1f', ';': None, '\u2026': None},
    'zh': {'.': '\u3002', ':': '\uff1a', '?': '\uff1f', '!': '\uff01', '?!': '\uff1f\uff01', '!?': '\uff01\uff1f', ';': None, '\u2026': None},
    'ko': {},
    'hi': {'.': '\u0964'}, 'bn': {'.': '\u0964'}, 'ne': {'.': '\u0964'}, 'mr': {},
    'ar': {'?': '\u061f', '?!': '\u061f!', '!?': '!\u061f', ';': None},
    'fa': {'?': '\u061f', '?!': '\u061f!', '!?': '!\u061f', ';': None},
    'ur': {'.': '\u06d4', '?': '\u061f', '?!': '\u061f!', '!?': '!\u061f', ';': None},
    'el': {'?': ';', '?!': None, '!?': None, ';': None},
    'he': {},
}
# Weblate checks zero-width spaces in these languages, but their writers use that character on purpose to mark a word break, so it is never removed.
ZERO_WIDTH_SPACE_KEPT = {'th', 'lo', 'my'}
# In these languages a final ? or ! is added only when the translation already contains the opening mark given here.
OPENING_MARKS = {'es': {'?': '\u00bf', '!': '\u00a1'}, 'ast': {'?': '\u00bf', '!': '\u00a1'}, 'gl': {'?': '\u00bf', '!': '\u00a1'}}
# SPACE_BEFORE gives the space a fix writes before a sign it adds or finds unspaced. A key is a full language code or a base code, and the full code wins. Canadian French puts a space only before the colon.
SPACE_BEFORE = {'fr': {':': '\u00a0', ';': '\u202f', '!': '\u202f', '?': '\u202f'}, 'fr_CA': {':': '\u00a0'}}


def base(language):
    return language.split('_')[0]


def lookup(table, language):
    return table.get(language, table.get(base(language)))


def ends(text, signs):
    return text.endswith(tuple(signs))


def differ(source, target, signs):
    return bool(source and target) and ends(source, signs) != ends(target, signs)


def strip_entities(text):
    return CDATA.sub(r'\1', ENTITY.sub(' ', text))


def begin_space(source, target, language):
    if len(source) <= 1 and len(target) <= 1 or not target.lstrip(' '):
        return False
    return len(source) - len(source.lstrip(' ')) != len(target) - len(target.lstrip(' '))


def end_space(source, target, language):
    if len(source) <= 1 and len(target) <= 1 or not source or not target.rstrip(' '):
        return False
    return len(source) - len(source.rstrip(' ')) != len(target) - len(target.rstrip(' '))


def begin_newline(source, target, language):
    return bool(source and target) and (source[0] == '\n') != (target[0] == '\n')


def end_newline(source, target, language):
    return differ(source, target, '\n')


def double_space(source, target, language):
    return not (len(source) <= 1 and len(target) <= 1) and bool(source) and '  ' not in source and '  ' in target


def zero_width_space(source, target, language):
    return base(language) not in ZERO_WIDTH_SPACE_LANGUAGES and '\u200b' not in source and '\u200b' in target


def arabic(char):
    # Weblate tests for a character of the Arabic script. This function stands in for Weblate's test: it accepts a letter, mark or digit with ARABIC in its Unicode name. Arabic punctuation and the kashida characters do not count.
    return char not in KASHIDA and unicodedata.category(char)[0] in 'LMN' and 'ARABIC' in unicodedata.name(char, '')


def kashida_runs(target):
    for match in re.finditer('[%s]+' % KASHIDA, target):
        if match.start() and match.end() < len(target) and arabic(target[match.start() - 1]) and arabic(target[match.end()]):
            yield match


def kashida(source, target, language):
    return any(kashida_runs(target))


def newline_count(source, target, language):
    return bool(source and target) and source.count('\n') != target.count('\n')


def end_stop(source, target, language):
    code = base(language)
    if code in NO_FINAL_SIGN or len(source) <= 4 or not target or source.endswith('...') and target[-1] == '\u2026':
        return False
    if code in CJK and source[-1] in ':;':
        return differ(source, target, CJK_LIST_END)
    if code in QUESTION_WORDS and target.endswith(QUESTION_WORDS[code]):
        return False
    return differ(source, target, FULL_STOPS.get(code, FULL_STOPS['']))


def end_colon(source, target, language):
    code = base(language)
    if code in NO_FINAL_SIGN or not source or not target:
        return False
    if code in CJK:
        return source[-1] in ':;' and not ends(target, CJK_LIST_END)
    return source_only('end_colon', source, target, code, COLONS)


def end_question(source, target, language):
    code = base(language)
    if code in NO_FINAL_SIGN or not source or not target or ends(source, INTERROBANGS) or ends(target, INTERROBANGS):
        return False
    if code in QUESTION_WORDS:
        return source.endswith('?') != target.endswith(QUESTION_WORDS[code])
    return source_only('end_question', source, target, code, QUESTION_MARKS)


def source_only(check, source, target, code, signs):
    if code not in SOURCE_ONLY[check]:
        return differ(source, target, signs)
    trigger, accepted = SOURCE_ONLY[check][code]
    return source.endswith(trigger) and not ends(target, accepted)


def end_exclamation(source, target, language):
    code = base(language)
    if code in NO_EXCLAMATION or not source or not target or ends(source, INTERROBANGS) or ends(target, INTERROBANGS):
        return False
    if code in INNER_EXCLAMATION and source[-1] == '!' and '\u00a1' in target and '!' in target:
        return False
    if source.endswith('Texy!') or target.endswith('Texy!'):
        return False
    return differ(source, target, EXCLAMATION_MARKS.get(code, EXCLAMATION_MARKS['']))


def end_interrobang(source, target, language):
    return differ(source, target, INTERROBANGS)


def end_ellipsis(source, target, language):
    if base(language) in NO_FINAL_SIGN or not target or source.endswith('...') and target[-1] == '\u2026':
        return False
    return differ(source, target, '\u2026')


def end_semicolon(source, target, language):
    if base(language) in QUESTION_SEMICOLON and source.endswith('?'):
        return False
    return differ(strip_entities(source), strip_entities(target), ';')


def unspaced(text, skipped=()):
    for i, char in enumerate(text):
        if char not in FRENCH_PUNCTUATION or any(start <= i < end for start, end in skipped):
            continue
        if i == 0:
            yield i
        elif (i + 1 == len(text) or unicodedata.category(text[i + 1]) in ('Zs', 'Ps', 'Pe')) and text[i - 1] not in SPACES + FRENCH_PUNCTUATION:
            yield i


def punctuation_spacing(source, target, language):
    bases, excluded = PUNCTUATION_SPACING
    return base(language) in bases and language not in excluded and bool(list(unspaced(strip_entities(target))))


RULES = {
    'begin_space': begin_space, 'end_space': end_space, 'begin_newline': begin_newline, 'end_newline': end_newline,
    'double_space': double_space, 'zero-width-space': zero_width_space, 'kashida': kashida,
    'end_stop': end_stop, 'end_colon': end_colon, 'end_question': end_question, 'end_exclamation': end_exclamation,
    'end_interrobang': end_interrobang, 'end_ellipsis': end_ellipsis, 'end_semicolon': end_semicolon,
    'punctuation_spacing': punctuation_spacing,
    # newline-count has no fix of its own. It is listed as a rule for two reasons. fix() then accepts newline-count next to begin_newline or end_newline, whose fix adds or removes the line break that was miscounted. And fix() rejects any fix that leaves the line count wrong.
    'newline-count': newline_count,
}


def fix_begin_space(source, target, language):
    return source[:len(source) - len(source.lstrip(' '))] + target.lstrip(' ')


def fix_end_space(source, target, language):
    return target.rstrip(' ') + source[len(source.rstrip(' ')):]


def fix_begin_newline(source, target, language):
    return '\n' + target if source.startswith('\n') else target.lstrip('\n')


def fix_end_newline(source, target, language):
    return target + '\n' if source.endswith('\n') else target.rstrip('\n')


def fix_double_space(source, target, language):
    # Two or more whitespace characters in a row in the English (spaces, no-break spaces, line breaks) are deliberate layout. Which characters the translation needs at that place is the translator's choice, so no fix is offered.
    # Two or more spaces before a line break are a Markdown line break, which collapsing would remove.
    return None if re.search(r'\s{2,}', source) or re.search(r' {2,}\n', target) else re.sub(' {2,}', ' ', target)


def fix_zero_width_space(source, target, language):
    return None if base(language) in ZERO_WIDTH_SPACE_KEPT else target.replace('\u200b', '')


def abbreviation(text):
    """Whether the full stop that ends `text` may belong to an abbreviation such as "etc.", "a. m." or "U.S.A.", in which case it is not a sentence end to remove."""
    words = text[:-1].split()
    last = words[-1] if words else ''
    return '.' in last or len(last) <= 3 and not last.isupper() or len(words) > 1 and words[-2].endswith('.')


def fix_kashida(source, target, language):
    for match in reversed(list(kashida_runs(target))):
        # Weblate's list also holds ligatures that carry a vowel mark; removing those would delete the mark, so only U+0640 is removed.
        if set(match.group(0)) == {'\u0640'}:
            target = target[:match.start()] + target[match.end():]
    return target


def fix_end(signs, source, target, language):
    signs = tuple(signs)
    sign = next((s for s in signs if source.endswith(s)), None)
    if sign is None:
        # A translation that contains \u00bf or \u00a1 may need the final sign as its closing mark, and a final full stop may belong to an abbreviation. Neither is safe to remove.
        if '\u00bf' in target or '\u00a1' in target or target.endswith('.') and abbreviation(target):
            return None
        while ends(target, signs):
            target = target[:-len(next(s for s in signs if target.endswith(s)))]
        return target.rstrip(SPACES)
    # A repeated English sign such as "..." or a translation that already ends with another punctuation mark (Unicode category Po) has no single right fix.
    # A translation that ends with a space has no certain place for the sign.
    if source[:-len(sign)].endswith(signs) or unicodedata.category(target[-1]) == 'Po' or ends(target, SPACES):
        return None
    native = lookup(NATIVE_SIGNS, language)
    if native is None:
        if not all(ord(c) <= 0x24f or unicodedata.name(c, '').startswith(('LATIN', 'CYRILLIC')) for c in target if c.isalpha()):
            return None
        native = {}
    sign = native.get(sign, sign)
    opening = lookup(OPENING_MARKS, language) or {}
    if sign is None or any(opening[c] not in target for c in sign if c in opening):
        return None
    return target + (lookup(SPACE_BEFORE, language) or {}).get(sign[0], '') + sign


def fix_punctuation_spacing(source, target, language):
    # Entities, tags, links and placeholders keep their text; a sign inside them that Weblate still flags leaves the check failing, so no fix is offered.
    skipped = list(untranslatable_spans(target))
    skipped.extend(m.span() for pattern in (ENTITY, CDATA, MARKDOWN_CODE, HTML_CODE) for m in pattern.finditer(target))
    spaces = lookup(SPACE_BEFORE, language) or {}
    for i in reversed([i for i in unspaced(target, skipped) if i]):
        if target[i] not in spaces:
            return None
        target = target[:i] + spaces[target[i]] + target[i:]
    return target


# Fixes run in this order, so whitespace is settled before final signs are compared and spaced.
FIXERS = {
    'begin_space': fix_begin_space, 'end_space': fix_end_space,
    'begin_newline': fix_begin_newline, 'end_newline': fix_end_newline,
    'double_space': fix_double_space,
    'zero-width-space': fix_zero_width_space,
    'kashida': fix_kashida,
    'end_stop': partial(fix_end, '.\u3002\u0964\u06d4\u0589\u0df4\u17d4\u1362\u1c7e\u104b'),
    'end_colon': partial(fix_end, COLONS),
    'end_question': partial(fix_end, QUESTION_MARKS),
    'end_exclamation': partial(fix_end, EXCLAMATION_MARKS['']),
    'end_interrobang': partial(fix_end, INTERROBANGS),
    'end_ellipsis': partial(fix_end, '\u2026'),
    'end_semicolon': partial(fix_end, ';'),
    'punctuation_spacing': fix_punctuation_spacing,
}


def failing(source, target, language):
    return {code for code, rule in RULES.items() if rule(source, target, language)}


def protected_tokens(text):
    return (
        Counter(text[start:end] for start, end in untranslatable_spans(text)),
        tokens(MARKDOWN_CODE, text),
        tokens(HTML_CODE, text),
    )


def fix_form(codes, source, target, language):
    before, text = failing(source, target, language), target
    for code, fixer in FIXERS.items():
        if code in codes and RULES[code](source, text, language):
            text = fixer(source, text, language)
            if text is None:
                return None
    if not text or failing(source, text, language) - (before - codes) or protected_tokens(text) != protected_tokens(target):
        return None
    return frozenset(before & codes), text


def fix(codes, sources, values, language):
    """Return the fixed plural forms, or None unless every reported check is mechanical, fails here, and passes after the fix."""
    language, codes = language_code(language), set(codes)
    if not codes or not codes <= RULES.keys() or not sources:
        return None
    reproduced, fixed = set(), []
    for value in values:
        # Weblate compares each translated form with the English form that the plural rules of the language pair it with. fix() does not know that pairing, so it fixes a form only when the singular and the plural English lead to the same fix.
        results = {fix_form(codes, source, value, language) for source in sources}
        if len(results) != 1 or None in results:
            return None
        form_codes, text = results.pop()
        reproduced |= form_codes
        fixed.append(text)
    return fixed if reproduced == codes and fixed != list(values) else None
