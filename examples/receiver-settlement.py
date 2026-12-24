"""Observe what SQLite INSERT receipts do and do not establish in a closed fixture."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

CASES = ('commit', 'rollback', 'same-version', 'wrong-version')


def example(case):
    if case not in CASES:
        raise ValueError('Unknown synthetic case')
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'fixture.sqlite'
        with closing(sqlite3.connect(path)) as writer, closing(sqlite3.connect(path)) as reader:
            writer.execute('CREATE TABLE effects (id INTEGER PRIMARY KEY, op TEXT UNIQUE NOT NULL, version TEXT NOT NULL)')
            writer.commit()
            def settled():
                return reader.execute('SELECT id, version FROM effects WHERE op = ? ORDER BY id', ('wanted',)).fetchall()
            with writer:
                if case in ('same-version', 'wrong-version'):
                    writer.execute('INSERT INTO effects(op, version) VALUES (?, ?)', ('wanted', 'v2' if case == 'same-version' else 'v1'))
                # A different operation is intentionally the last committed insert.
                writer.execute('INSERT INTO effects(op, version) VALUES (?, ?)', ('other', 'v2'))
            before = settled()
            prior_id = writer.execute('SELECT last_insert_rowid()').fetchone()[0]
            writer.execute('BEGIN')
            cursor = writer.execute('INSERT INTO effects(op, version) VALUES (?, ?) ON CONFLICT(op) DO NOTHING RETURNING id', ('wanted', 'v2'))
            returned = [row[0] for row in cursor.fetchall()]
            returned_lastrowid = cursor.lastrowid
            changes = writer.execute('SELECT changes()').fetchone()[0]
            while_open = settled()  # A separate connection observes settled rows only.
            if case == 'rollback':
                writer.rollback()
            else:
                writer.commit()
            after = settled()
            # Complete only because this is a closed fixture, with no future writer.
            export = {'complete': True, 'effects': [
                {'authority': 'synthetic-sqlite', 'effectId': str(effect_id), 'matches': version == 'v2'}
                for effect_id, version in after
            ]}
            return {'case': case, 'sqlite': sqlite3.sqlite_version,
                    'previous_last_insert_id': prior_id,
                    'returned_ids': returned, 'cursor_lastrowid': returned_lastrowid,
                    'changes': changes, 'before': before, 'visible_to_reader_before_commit': while_open,
                    'after': after, 'last_insert_id_after_settlement': writer.execute('SELECT last_insert_rowid()').fetchone()[0],
                    'receiver_export': export}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('case', choices=CASES)
    p.add_argument('--export-only', action='store_true')
    a = p.parse_args()
    r = example(a.case)
    print(json.dumps(r['receiver_export'] if a.export_only else r))
