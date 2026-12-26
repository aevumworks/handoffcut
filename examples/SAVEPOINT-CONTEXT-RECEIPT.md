# Successful savepoint release is not necessarily outer settlement

Python's SQLite connection context manager does not itself always open
a transaction. SQLite [savepoint semantics](https://www.sqlite.org/lang_savepoint.html)
distinguish a top-level release (which commits) from an inner release
(which leaves the outer transaction open). The
[Python 3.12 transaction-control documentation](https://docs.python.org/3.12/library/sqlite3.html#transaction-control)
also distinguishes legacy and explicit autocommit policies.

## Actual local replay

Each case creates a fresh SQLite file, commits the schema before the
experiment, opens a second independent reader, inserts one invented
wanted effect inside a named savepoint, releases it, and then either
exits the Python connection context normally or raises an exception.
A final fresh reader checks the result after the writer's connection
closes. No outside requests or real side effects are involved.

Measured on CPython 3.12.16 / SQLite 3.55.0:

| Context configuration | Outer transaction before SAVEPOINT | Reader sees wanted immediately after RELEASE | Wanted present after normal exit | Wanted present after exception |
| --- | --- | --- | --- | --- |
| Legacy DEFERRED, no prior DML | no | yes | yes | yes |
| Legacy DEFERRED, prior unrelated INSERT | yes | no | yes | no |
| Legacy with explicit BEGIN | yes | no | yes | no |
| Python 3.12+ autocommit=False | yes | no | yes | no |

In all eight controls, INSERT and RELEASE succeed, and the independent
reader sees no wanted row before RELEASE. Yet the two legacy-empty
controls are already committed when the context exits. An exception
after that release cannot undo the settled effect. The other three
rollback controls have no wanted row after the outer transaction
rolls back. This is documented SQLite/Python behavior, not a database
defect or crash-durability experiment.

```sh
python examples/savepoint-context-receipt.py legacy-empty rollback
python examples/savepoint-context-receipt.py explicit-begin rollback
python examples/savepoint-context-receipt.py pep249 rollback
```

The last mode needs Python 3.12+; the legacy and explicit BEGIN
controls support Python 3.10+. To evaluate the observed complete
synthetic receiver export rather than the writer's local success:

```sh
python examples/savepoint-context-receipt.py legacy-empty rollback --export-only | node cli.mjs receipt-summary -
python examples/savepoint-context-receipt.py explicit-begin rollback --export-only | node cli.mjs receipt-summary -
```

The existing receipt returns yes/yes for the first and no/no for the
second. Only the closed fixture can assert `complete: true`: the writer
has closed, there are no other writers, and the final reader queried all
wanted effects. This does not establish application-wide exactly-once
behavior, filesystem power-loss durability, or whether any retry is
authorized. If an application expects the entire outer operation to
be atomic, establish and verify its actual transaction boundary instead
of assuming the presence of a Python context manager does so.
