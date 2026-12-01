"""Find English text and terms translated in several ways, and turn the reviewer's choice of one rendering into problems to review."""
from collections import Counter
import json
import os
import re
import unicodedata

from core import digest, forms, prose, untranslatable_spans
from glossary import contains, term_matches, variants

OBSERVATION_FIELDS = ('term', 'rendering', 'key')
# The analysis compares every translated entry with every term unknown to the glossary, so MAX_OBSERVATIONS, MAX_TERMS and MAX_RENDERINGS keep an oversized agent file from blocking the application. MAX_TEXT bounds each text that comes from the agent or from the browser.
MAX_OBSERVATIONS = 2000
MAX_TERMS = 300
MAX_RENDERINGS = 50
MAX_TEXT = 200
PAGE_SIZE = 100
REPEAT = {'code': 'repeat', 'name': 'Inconsistent translation', 'description': 'The same English text has another translation elsewhere, and the reviewer chose which one to keep.'}
TERM = {'code': 'term', 'name': 'Inconsistent term', 'description': 'This string renders a term in a way the reviewer chose to replace.'}


def plain(value):
    """Whether an untrusted value is short one-line text that can be shown, matched and stored in a glossary."""
    return isinstance(value, str) and bool(value.strip()) and len(value) <= MAX_TEXT and not any(ord(char) < 32 for char in value)


def whole_word(word):
    # The boundaries are those of glossary.contains(), so that a group holds the strings that the terminology warnings of the review also find.
    return re.compile(r'(?<!\w)' + re.escape(word) + r'(?!\w)', re.I)


def translated(english, target):
    for entry_key, entry in target.by_key.items():
        source, values = english.by_key.get(entry_key), forms(entry)
        if source and 'fuzzy' not in entry.flags and all(value.strip() for value in values):
            yield entry_key, {'key': entry_key, 'context': entry.msgctxt or '', 'target': values,
                              'source': [source.msgid] + ([source.msgid_plural] if source.msgid_plural else [])}


def readable(values):
    return '\n'.join(prose(value) for value in values)


def group_id(kind, source):
    return digest(json.dumps([kind, source], ensure_ascii=False))


def same_family(first, second):
    """Whether two renderings look like grammatical forms of the same words: as many words in each, and every pair of words differing only by an ending of one or two letters. This recognises most number, gender and case endings in languages that inflect at the end of a word ("mondial", "mondiaux"). A noun and its adjective ("monde", "mondial") differ by more and stay separate, as do any two renderings the rule does not recognise."""
    left, right = first.casefold().split(), second.casefold().split()
    if not left or len(left) != len(right):
        return False
    for one, other in zip(left, right):
        shared = len(os.path.commonprefix([one, other]))
        # Articles and other very short words change almost entirely ("le", "la", "les"), so one shared first letter is enough for a pair of them to count as the same word.
        if max(len(one), len(other)) - shared > 2 or shared < (1 if min(len(one), len(other)) <= 3 else 3):
            return False
    return True


def group(kind, source, glossary, buckets, preferred=(), forms=None):
    # buckets maps (text, status) to entries. sorted() is stable, so renderings used equally often keep the order they were first found in.
    # 'forms' lists the texts that count as that rendering: the rendering itself, and for a term found by the agent also its other grammatical forms.
    renderings = [{'text': text, 'status': status, 'entries': entries, 'forms': (forms or {}).get(text, [text] if text else [])}
                  for (text, status), entries in sorted(buckets.items(), key=lambda pair: -len(pair[1]))]
    # 'inflection' marks a repeated text whose translations are all forms of the same words, which is usually agreement with the context and not an inconsistency.
    texts = [item['text'] for item in renderings]
    inflection = kind == 'repeat' and all(same_family(texts[0], text) for text in texts[1:])
    return {'id': group_id(kind, source), 'kind': kind, 'source': source, 'glossary': glossary, 'preferred': list(preferred), 'inflection': inflection, 'renderings': renderings}


def repeats(english, target):
    by_source = {}
    for _, item in translated(english, target):
        if len(item['source']) == 1:
            by_source.setdefault(item['source'][0], {}).setdefault((item['target'][0], None), []).append(item)
    return [group('repeat', source, False, buckets) for source, buckets in by_source.items() if len(buckets) > 1]


def families(words):
    """Map each rendering to the first listed rendering of the same family (see same_family())."""
    result = {}
    for word in words:
        result[word] = next((first for first in dict.fromkeys(result.values()) if same_family(first, word)), word)
    return result


def rendering(term, text, glossary, language):
    """The bucket of one translated text for a term: (the rendering found or None, the status of that rendering)."""
    if glossary:
        candidates = [(word, 'forbidden') for word in variants(term['forbidden'], language)] + [(word, 'preferred') for word in variants(term['preferred'], language)]
    else:
        # The agent reports each form it sees, so "mondial", "mondiale" and "mondiaux" arrive as three renderings. Forms of one family are one rendering, named after the first form listed.
        family = families(term['preferred'])
        candidates = [(word, None) for word in term['preferred']]
    # A rendering that only occurs inside a longer one does not count: a string that says "delegado de la WCA" does not use the shorter rendering "delegado". Longer renderings are therefore looked for first, and blanked once found.
    found = []
    for word, status in sorted(candidates, key=lambda pair: -len(pair[0])):
        pattern = whole_word(word)
        if pattern.search(text):
            found.append((word, status))
            text = pattern.sub(' ', text)
    hit = next((item for item in found if item[1] == 'forbidden'), found[0] if found else None)
    if not hit:
        return None, None
    if not glossary:
        return family[hit[0]], None
    # Every preferred form of a glossary term is the same rendering, named after the first preferred form.
    return (term['preferred'][0], 'preferred') if hit[1] == 'preferred' else hit


def term_groups(english, target, terms, glossary=True, language=''):
    # term_matches() returns the term dicts it was given, so their identity links a match back to its term.
    buckets = {id(term): {} for term in terms}
    for _, item in translated(english, target):
        text = readable(item['target'])
        for term, uncovered in term_matches(terms, readable(item['source'])):
            if uncovered:
                buckets[id(term)].setdefault(rendering(term, text, glossary, language), []).append(item)
    result = []
    for term in terms:
        found = buckets[id(term)]
        if sum(text is not None for text, _ in found) > 1 or any(status == 'forbidden' for _, status in found):
            forms = {}
            if not glossary:
                for word, first in families(term['preferred']).items():
                    forms.setdefault(first, []).append(word)
            grouped = group('term', term['source'][0], glossary, found, term['preferred'] if glossary else (), forms)
            candidates = variants(term['preferred'] + term['forbidden'], language) if glossary else term['preferred']
            for item in grouped['renderings']:
                selected = {word.casefold() for word in item['forms']}
                item['protected'] = [word for word in candidates if word.casefold() not in selected and
                                     any(len(word) > len(form) and whole_word(form).search(word) for form in item['forms'])]
            result.append(grouped)
    return result


def verified(observations, english, target):
    # The agent writes observations as JSON, which never holds a tuple; groups() passes its default empty tuple.
    if not isinstance(observations, (list, tuple)):
        return [], 1
    known = dict(translated(english, target))
    kept = []
    for observation in observations[:MAX_OBSERVATIONS]:
        if not isinstance(observation, dict) or not all(plain(observation.get(field)) for field in OBSERVATION_FIELDS):
            continue
        clean = {field: observation[field].strip() for field in OBSERVATION_FIELDS}
        item = known.get(clean['key'])
        if item and contains(readable(item['source']), [clean['term']]) and contains(readable(item['target']), [clean['rendering']]):
            kept.append(clean)
    return kept, len(observations) - len(kept)


def unknown_terms(pairs, glossary):
    """Glossary-shaped terms built from (English term, rendering) pairs, without the terms the glossary already covers, and limited to MAX_TERMS terms of MAX_RENDERINGS renderings."""
    covered = {word.casefold() for term in glossary for word in variants(term['source'], 'en')}
    found = {}
    for english_term, text in pairs:
        # English inflections known to variants() count as the same term, so "competition" and "Competitions" give one group.
        words = frozenset(word.casefold() for word in variants([english_term], 'en'))
        if words & covered or words not in found and len(found) >= MAX_TERMS:
            continue
        term = found.setdefault(words, {'source': [english_term], 'preferred': [], 'forbidden': []})
        if text.casefold() not in {word.casefold() for word in term['preferred']} and len(term['preferred']) < MAX_RENDERINGS:
            term['preferred'].append(text)
    return list(found.values())


def chosen_terms(choices, glossary):
    """The terms unknown to the glossary that the reviewer's choices name, each with the renderings the reviewer was shown. Such a choice carries the English term in 'term' and those renderings in 'renderings'. Malformed choices are skipped."""
    pairs = []
    for choice in choices if isinstance(choices, list) else []:
        if isinstance(choice, dict) and plain(choice.get('term')) and isinstance(choice.get('renderings'), list):
            pairs += [(choice['term'].strip(), text.strip()) for text in choice['renderings'] if plain(text)]
    return unknown_terms(pairs, glossary)


def groups(english, target, glossary, observations=(), language='', chosen=None):
    """Every group of the translation. The terms unknown to the glossary come from the agent's `observations`. When the groups are computed again to apply the reviewer's choices, those terms come from `chosen` instead (see chosen_terms())."""
    kept, discarded = verified(observations, english, target)
    terms = chosen if chosen is not None else [term for term in unknown_terms([(item['term'], item['rendering']) for item in kept], glossary) if len(term['preferred']) > 1]
    return {'groups': repeats(english, target) + term_groups(english, target, glossary, True, language) + term_groups(english, target, terms, False, language),
            'discarded': discarded}


def substitute(text, old, new, protected=()):
    old_forms = sorted([old] if isinstance(old, str) else old, key=len, reverse=True)
    alternatives = '|'.join('(' + re.escape(form) + ')' for form in old_forms)
    word = re.compile(r'(?<!\w)(?:' + alternatives + r')(?!\w)', re.I)
    exclusions = [whole_word(form) for form in protected]

    def replace(offset, match, reserved):
        if any(start < match.end() and match.start() < stop for start, stop in reserved):
            return match.group(0)
        # A combining mark next to the match can be part of the same word.
        following = match.string[match.end():match.end() + 1]
        if following and unicodedata.category(following).startswith('M'):
            return match.group(0)
        before = text[:offset + match.start()]
        sentence_start = not before.strip() or before.rstrip()[-1] in '.!?\u2026' or '\n' in before[len(before.rstrip()):]
        original = old_forms[match.lastindex - 1]
        if sentence_start and match.group(0)[:1].isupper() and original[:1].islower():
            return new[:1].upper() + new[1:]
        return new

    # A technical span is copied untouched and acts as a word boundary.
    parts, start = [], 0
    for end, after in [*untranslatable_spans(text), (len(text), len(text))]:
        prose_part = text[start:end]
        reserved = [match.span() for pattern in exclusions for match in pattern.finditer(prose_part)]
        parts.append(word.sub(lambda match: replace(start, match, reserved), prose_part))
        parts.append(text[end:after])
        start = after
    return ''.join(parts)


def technical_tokens(text):
    return Counter(text[start:end] for start, end in untranslatable_spans(text))


def fixed(values, changes):
    # A change is None (no fix possible), ('repeat', translation) or ('term', forms of the replaced rendering, new, protected forms).
    if None in changes or len(changes) > 1 and any(change[0] == 'repeat' for change in changes):
        return None
    result = list(values)
    for change in changes:
        if change[0] == 'repeat':
            result = [change[1]]
            continue
        _, old, new, protected = change
        replaced = [substitute(value, old, new, protected) for value in result]
        # A plural form can hold another inflection of the term, which substitute() does not find. A fix that replaces the term in some forms only would be worse than no fix.
        if any(before == after for before, after in zip(result, replaced)):
            return None
        result = replaced
    if result != values and len(result) == len(values) and all(
            technical_tokens(before) == technical_tokens(after) for before, after in zip(values, result)):
        return result
    return None


def valid_choice(choice, found):
    if not isinstance(choice, dict) or not isinstance(choice.get('id'), str) or choice['id'] not in found:
        return None
    current, keep, replace = found[choice['id']], choice.get('keep'), choice.get('replace')
    keys = choice.get('keys', [])
    if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
        return None
    if not isinstance(replace, list) or not all(text is None or isinstance(text, str) for text in replace):
        return None
    if current['kind'] == 'repeat':
        return (current, keep, replace, {}) if keep in [item['text'] for item in current['renderings']] else None
    # 'with' is an optional field of the choice. For a term, 'with' gives the text that replaces one rendering when the kept translation does not fit as it stands: "mondial" may have to become "du monde" where the kept translation is "monde".
    wording = choice.get('with') if isinstance(choice.get('with'), dict) else {}
    return (current, keep.strip(), replace, {text: value.strip() for text, value in wording.items() if plain(value)}) if plain(keep) else None


def problems(found, choices):
    """Apply the reviewer's choices to the groups `found`. A choice is {'id': group id, 'keep': the translation to keep, 'replace': [translations to replace, None for the entries with none of the listed translations], 'with': optional {replaced translation of a term: the text to put in its place, when that text is not the kept translation}, 'keys': selected preview entry keys, 'skip': optional [keys of the entries to leave out]}. Returns 'problems': {entry key: {'problems': [...], 'fix': [forms] when a replacement is possible}}, 'applied': the choices that matched a group, each with the kind, source and glossary flag of that group, and 'unknown': the number of choices that match no group or are malformed."""
    if not isinstance(choices, list):
        return {'problems': {}, 'applied': [], 'unknown': 1}
    found = {current['id']: current for current in found}
    pending, applied, unknown = {}, [], 0
    for choice in choices:
        checked = valid_choice(choice, found)
        if not checked:
            unknown += 1
            continue
        current, keep, replace, wording = checked
        skipped = {entry_key for entry_key in choice.get('skip', []) if isinstance(entry_key, str)} if isinstance(choice.get('skip'), list) else set()
        selected = set(choice['keys']) if 'keys' in choice else None
        used = []
        for item in current['renderings']:
            text = item['text']
            # The preferred rendering of a glossary term is what the glossary asks for, so that rendering is never replaced.
            if text not in replace or item['status'] == 'preferred':
                continue
            if current['kind'] == 'repeat':
                if text == keep:
                    continue
                problem, change = dict(REPEAT, detail=f'{text} → {keep}'), ('repeat', keep)
            elif text is None:
                problem, change = dict(TERM, detail=f"{current['source']} → {keep}"), None
            elif text.casefold() == wording.get(text, keep).casefold():
                continue
            else:
                problem, change = dict(TERM, detail=f'{text} → {wording.get(text, keep)}'), ('term', item['forms'], wording.get(text, keep), item.get('protected', []))
            for entry in item['entries']:
                if entry['key'] in skipped or (selected is not None and entry['key'] not in selected):
                    continue
                used.append(text)
                fields = pending.setdefault(entry['key'], {'target': entry['target'], 'problems': [], 'changes': []})
                if problem not in fields['problems']:
                    fields['problems'].append(problem)
                    fields['changes'].append(change)
        if used:
            applied.append({'kind': current['kind'], 'source': current['source'], 'glossary': current['glossary'],
                            'keep': keep, 'replace': list(dict.fromkeys(used))})
    result = {}
    for entry_key, fields in pending.items():
        result[entry_key] = {'problems': fields['problems']}
        fix = fixed(fields['target'], fields['changes'])
        if fix:
            result[entry_key]['fix'] = fix
    return {'problems': result, 'applied': applied, 'unknown': unknown}
