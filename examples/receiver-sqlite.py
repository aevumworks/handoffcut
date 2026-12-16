#!/usr/bin/env python3
"""Export one synthetic receiver snapshot from an in-memory SQLite database."""

import argparse
import json
import sqlite3
from contextlib import closing

AUTHORITY = "demo-sqlite-receiver"
OPERATION = "release-17"
TARGET = "archive-inbox"
EXPECTED_VERSION = "v2"
CUTOFF = 5  # Inclusive receiver settlement sequence, not an observation timestamp.
CASES = ("replay", "duplicate", "partial", "wrong-version")


def export_example(case):
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE settled_effects (
                effect_id INTEGER PRIMARY KEY,
                operation TEXT NOT NULL,
                target TEXT NOT NULL,
                artifact_version TEXT NOT NULL,
                settled_sequence INTEGER NOT NULL UNIQUE
            );
            CREATE TABLE observations (
                observation_id INTEGER PRIMARY KEY,
                effect_id INTEGER NOT NULL REFERENCES settled_effects(effect_id)
            );
        """)
        with db:  # Commit receiver effects before the export reads them.
            rows = [
                (1, OPERATION, TARGET, EXPECTED_VERSION, 1),
                (3, "unrelated-release", TARGET, EXPECTED_VERSION, 3),
                (4, OPERATION, "other-inbox", EXPECTED_VERSION, 4),
                (5, OPERATION, TARGET, EXPECTED_VERSION, 6),  # After the cut.
            ]
            if case != "replay":
                version = "v1" if case == "wrong-version" else EXPECTED_VERSION
                rows.append((2, OPERATION, TARGET, version, 2))
            db.executemany("INSERT INTO settled_effects VALUES (?, ?, ?, ?, ?)", rows)
            db.execute("INSERT INTO observations(effect_id) VALUES (1)")
            if case == "replay":
                db.execute("INSERT INTO observations(effect_id) VALUES (1)")

        # Partial simulates visibility ending after one observation; it loses the
        # second committed effect. Closed cases read the whole synthetic ledger.
        last_observation = 1 if case == "partial" else None
        records = db.execute("""
            SELECT e.effect_id, e.artifact_version
            FROM settled_effects AS e
            LEFT JOIN observations AS o ON o.effect_id = e.effect_id
            WHERE e.operation = ? AND e.target = ? AND e.settled_sequence <= ?
              AND (? IS NULL OR o.observation_id <= ?)
            ORDER BY e.effect_id, o.observation_id
        """, (OPERATION, TARGET, CUTOFF, last_observation, last_observation))
        # Compare versions, do not filter mismatches out. An observation ID is
        # not an effect identity: replays retain the receiver-issued effect ID.
        result = {"effects": [
            {"authority": AUTHORITY, "effectId": str(effect_id),
             "matches": version == EXPECTED_VERSION}
            for effect_id, version in records
        ]}
        if last_observation is None:
            # This assertion is justified only by the closed synthetic fixture.
            result["complete"] = True
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    print(json.dumps(export_example(parser.parse_args().case)))
