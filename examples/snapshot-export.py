"""Closed SQLite replay: a paginated mutable list needs a defined snapshot.

Only fictional IDs in temporary local databases; no receiver or sends.
"""
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

MODES = ('offset', 'keyset', 'highwater', 'snapshot')
MUTATIONS = {'none': None, 'seen': 1, 'unseen': 3}


def read_ids(db, sql='SELECT id FROM items ORDER BY id', params=()):
    return [row[0] for row in db.execute(sql, params)]


def run(path, mode, deletion):
    reader = sqlite3.connect(path, isolation_level=None)
    writer = sqlite3.connect(path, isolation_level=None)
    try:
        if reader.execute('PRAGMA journal_mode=WAL').fetchone()[0] != 'wal':
            raise RuntimeError('fixture requires WAL')
        writer.execute('CREATE TABLE items(id INTEGER PRIMARY KEY)')
        writer.executemany('INSERT INTO items VALUES (?)', [(i,) for i in range(1, 7)])
        initial = read_ids(writer)
        if mode == 'snapshot':
            reader.execute('BEGIN')
        high = reader.execute('SELECT max(id) FROM items').fetchone()[0]
        page = read_ids(reader, 'SELECT id FROM items ORDER BY id LIMIT 2')
        observed = page[:]
        if deletion is not None:
            writer.execute('BEGIN')
            writer.execute('DELETE FROM items WHERE id=?', (deletion,))
            writer.execute('INSERT INTO items VALUES (7)')
            writer.commit()
        final = read_ids(writer)
        while page:
            if mode in ('offset', 'snapshot'):
                page = read_ids(reader, 'SELECT id FROM items ORDER BY id LIMIT 2 OFFSET ?', (len(observed),))
            elif mode == 'highwater':
                page = read_ids(reader, 'SELECT id FROM items WHERE id>? AND id<=? ORDER BY id LIMIT 2', (observed[-1], high))
            elif mode == 'keyset':
                page = read_ids(reader, 'SELECT id FROM items WHERE id>? ORDER BY id LIMIT 2', (observed[-1],))
            else:
                raise ValueError('unknown mode')
            observed.extend(page)
        if mode == 'snapshot':
            reader.commit()
        return dict(initial=initial, final=final, observed=observed,
                    same_initial=observed == initial, same_final=observed == final,
                    equal_count_to_initial=len(observed) == len(initial),
                    missing_initial=sorted(set(initial)-set(observed)),
                    added_vs_initial=sorted(set(observed)-set(initial)))
    finally:
        reader.close()
        writer.close()


def experiment():
    cases = {}
    with TemporaryDirectory(prefix='snapshot-export-') as directory:
        root = Path(directory)
        for mutation, deletion in MUTATIONS.items():
            cases[mutation] = {mode:run(root/f'{mutation}-{mode}.db',mode,deletion) for mode in MODES}
    expected = {'none': [[1,2,3,4,5,6]]*4,
                'seen': [[1,2,4,5,6,7],[1,2,3,4,5,6,7],[1,2,3,4,5,6],[1,2,3,4,5,6]],
                'unseen': [[1,2,4,5,6,7],[1,2,4,5,6,7],[1,2,4,5,6],[1,2,3,4,5,6]]}
    for mutation in MUTATIONS:
        actual = [cases[mutation][mode]['observed'] for mode in MODES]
        if actual != expected[mutation]:
            raise RuntimeError(f'unexpected {mutation} replay: {actual}')
    return {'sqlite': sqlite3.sqlite_version, 'cases': cases}


if __name__ == '__main__':
    print(json.dumps(experiment(), indent=2))
