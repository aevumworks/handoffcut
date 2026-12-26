"""Native deferred FK commit failure does not necessarily settle receiver state."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

MODES=('valid_parent','failed_commit_then_rollback','failed_commit_then_repair')


def example(mode):
    if mode not in MODES: raise ValueError('unsupported fixture')
    with TemporaryDirectory(prefix='handoff-deferred-') as temp:
        p=Path(temp)/'receiver.sqlite'
        with closing(sqlite3.connect(p)) as writer,closing(sqlite3.connect(p)) as reader:
            writer.execute('PRAGMA foreign_keys=ON')
            if writer.execute('PRAGMA foreign_keys').fetchone()!=(1,):raise RuntimeError('FK enforcement unavailable')
            writer.executescript('CREATE TABLE parents(id INTEGER PRIMARY KEY); '
                'CREATE TABLE effects(id INTEGER PRIMARY KEY, parent INTEGER NOT NULL REFERENCES parents(id) '
                'DEFERRABLE INITIALLY DEFERRED, op TEXT UNIQUE NOT NULL);')
            if mode=='valid_parent':writer.execute('INSERT INTO parents VALUES(4)');writer.commit()
            query='SELECT id,parent,op FROM effects ORDER BY id'
            writer.execute('BEGIN')
            returned=writer.execute("INSERT INTO effects(parent,op) VALUES(4,'wanted') RETURNING id,parent").fetchall()
            pending=reader.execute(query).fetchall()
            error=None
            try:writer.commit()
            except sqlite3.IntegrityError as exc:error=type(exc).__name__
            active=writer.in_transaction
            writer_visible=writer.execute(query).fetchall()
            after_first=reader.execute(query).fetchall()
            if mode=='failed_commit_then_rollback':writer.rollback()
            elif mode=='failed_commit_then_repair':
                # Same live transaction: add the missing parent, do not insert the effect again.
                writer.execute('INSERT INTO parents VALUES(4)');writer.commit()
            settled=reader.execute(query).fetchall()
            parents=reader.execute('SELECT id FROM parents ORDER BY id').fetchall()
            export={'complete':True,'effects':[{'authority':'fixture-receiver','effectId':str(i),
                    'matches':parent==4 and (4,) in parents} for i,parent,op in settled if op=='wanted']}
            # Before explicit settlement, a separate reader sees no row but
            # cannot establish that the active pending transaction won't commit.
            first_export={'complete':not active,'effects':[{'authority':'fixture-receiver','effectId':str(i),
                    'matches':parent==4} for i,parent,op in after_first if op=='wanted']}
            return {'mode':mode,'sqlite':sqlite3.sqlite_version,'returning':returned,
                    'reader_before_commit':pending,'first_commit_error':error,'transaction_active_after_first':active,
                    'writer_after_first':writer_visible,'reader_after_first':after_first,'first_export':first_export,
                    'reader_after_settlement':settled,'parents_after_settlement':parents,
                    'transaction_active_after_settlement':writer.in_transaction,'export':export}


if __name__=='__main__':print(json.dumps([example(mode) for mode in MODES],indent=2))
