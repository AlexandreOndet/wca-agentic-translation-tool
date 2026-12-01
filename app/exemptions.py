"""Problems a reviewer marked as not a problem, kept for every later session of the data folder."""
from datetime import datetime, timezone
import json
from pathlib import Path

from core import ReviewError, atomic_write, digest


def fingerprint(component, language, key, code, detail, target):
    # The translated forms are part of the fingerprint, so a mark stops applying as soon as the translation changes.
    return digest(json.dumps([component, language, key, code, detail, target], ensure_ascii=False))


def mark_fingerprint(item):
    return fingerprint(item['component'], item['language'], item['key'], item['code'], item.get('detail', ''), item['target'])


class Exemptions:
    def __init__(self, data_dir):
        self.path = Path(data_dir) / 'exemptions.json'

    def records(self):
        if not self.path.exists():
            return {}
        try:
            document = json.loads(self.path.read_text(encoding='utf-8'))
            records = document['records']
            if document.get('version') != 1 or not isinstance(records, dict) or not all(isinstance(record, dict) for record in records.values()):
                raise ValueError()
            return records
        except (ValueError, KeyError, TypeError, OSError):
            raise ReviewError('Could not read exemptions.json. The file was not modified.') from None

    def write(self, records):
        atomic_write(self.path, json.dumps({'version': 1, 'records': records}, ensure_ascii=False, indent=2) + '\n')

    def mark(self, items, marked=True):
        self.write(self.updated(self.records(), items, marked))

    @staticmethod
    def updated(records, items, marked):
        """Build the next exemption records without changing any saved state."""
        updated = records.copy()
        for item in items:
            identifier = mark_fingerprint(item)
            if marked:
                updated.setdefault(identifier, dict(item, marked_at=datetime.now(timezone.utc).isoformat(), reported=True))
            else:
                updated.pop(identifier, None)
        return updated

    def refresh(self, component, language, reported):
        """Set the 'reported' field of every mark of one translation: True while Weblate still reports the marked check, False once it no longer does. `reported` holds the fingerprints of every check Weblate reported in the sync that just ran. Workspace.snapshot() lists the marks with a true 'reported' field as checks to dismiss in Weblate."""
        records = self.records()
        changed = False
        for identifier, record in records.items():
            if record.get('component') == component and record.get('language') == language and record.get('reported') != (identifier in reported):
                record['reported'] = identifier in reported
                changed = True
        if changed:
            self.write(records)
