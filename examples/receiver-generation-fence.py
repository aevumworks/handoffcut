"""Native SQLite takeover: a stale completion can overwrite a current task result."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

CASES = (
    ("blind_after_new_completion", "blind", "late"),
    ("prechecked_after_new_completion", "prechecked", "late"),
    ("atomic_after_new_completion", "atomic", "late"),
    ("blind_before_new_completion", "blind", "between"),
    ("atomic_before_new_completion", "atomic", "between"),
    ("current_worker_retry", "atomic", "retry"),
    ("no_takeover", "atomic", "alone"),
)


def example(name, policy, order):
    with TemporaryDirectory(prefix="handoff-fence-") as tmp:
        path = Path(tmp) / "receiver.sqlite"
        with closing(sqlite3.connect(path, isolation_level=None)) as old, \
             closing(sqlite3.connect(path, isolation_level=None)) as new, \
             closing(sqlite3.connect(path, isolation_level=None)) as reader:
            old.executescript("""
                CREATE TABLE job (
                    id INTEGER PRIMARY KEY, generation INTEGER NOT NULL,
                    owner TEXT NOT NULL, state TEXT NOT NULL, artifact TEXT,
                    produced_generation INTEGER, produced_by TEXT
                );
                INSERT INTO job(id,generation,owner,state) VALUES(1,1,'A','running');
            """)
            query = ("SELECT generation,owner,state,artifact,produced_generation,"
                     "produced_by FROM job WHERE id=1")
            def observe(connection=reader):
                return list(connection.execute(query).fetchone())

            initial = observe()
            # A successful precheck can be invalidated before the completion write.
            precheck = old.execute("SELECT 1 FROM job WHERE id=1 AND generation=1 "
                                   "AND owner='A' AND state='running'").fetchone() is not None
            old_results = []
            new_results = []
            observations = {"initial": initial}

            def complete(connection, generation, owner, guarded):
                connection.execute("BEGIN IMMEDIATE")
                sql = ("UPDATE job SET state='done', artifact=?, produced_generation=?, "
                       "produced_by=? WHERE id=1")
                args = [owner + "-artifact", generation, owner]
                if guarded:
                    sql += " AND generation=? AND owner=? AND state='running'"
                    args += [generation, owner]
                count = connection.execute(sql, args).rowcount
                pending = observe()
                connection.commit()
                return {"changed_rows": count, "independent_before_commit": pending,
                        "independent_after_commit": observe()}

            if order == "alone":
                old_results.append(complete(old, 1, "A", True))
                expected = (1, "A")
            else:
                # This controlled takeover stands for an already-authorized
                # scheduler decision; it is not a wall-clock lease implementation.
                new.execute("BEGIN IMMEDIATE")
                claim = new.execute("UPDATE job SET generation=generation+1,owner='B' "
                                    "WHERE id=1 AND generation=1 AND state='running'").rowcount
                if claim != 1:
                    raise RuntimeError("fixture takeover unsuccessful")
                observations["before_takeover_commit"] = observe()
                new.commit()
                observations["after_takeover_commit"] = observe()
                expected = (2, "B")
                if order == "between":
                    old_results.append(complete(old, 1, "A", policy == "atomic"))
                new_results.append(complete(new, 2, "B", True))
                if order == "late":
                    old_results.append(complete(old, 1, "A", policy == "atomic"))
                if order == "retry":
                    new_results.append(complete(new, 2, "B", True))

            final = observe()
            generation, owner = expected
            # Complete is justified only for this closed synthetic store.
            # A row marked done is not evidence it came from the current generation.
            naive = final[2] == "done"
            bound = (final == [generation, owner, "done", owner + "-artifact", generation, owner])
            def export(matches):
                return {"complete": True, "effects": [{"authority": "fixture-receiver",
                        "effectId": "1", "matches": matches}]}
            return {"case": name, "policy": policy, "order": order,
                    "sqlite": sqlite3.sqlite_version, "old_precheck": precheck,
                    "scheduler_observations": observations, "old_completions": old_results,
                    "new_completions": new_results, "settled": final,
                    "naive_export": export(naive), "generation_bound_export": export(bound)}


if __name__ == "__main__":
    print(json.dumps([example(*case) for case in CASES], indent=2))
