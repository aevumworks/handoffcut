"""Enter the warning scope before attempting optional filter configuration."""
from contextlib import contextmanager
import warnings


@contextmanager
def configured_warnings(*, record=False, action=None, category=Warning,
                        lineno=0, append=False):
    """Configure a temporary warning scope, unwinding it if setup raises.

    Uses public APIs only. Does not promise thread isolation on Python
    configurations where warnings.catch_warnings changes global state.
    Invalid filters retain the native exception type.
    """
    with warnings.catch_warnings(record=record) as messages:
        if action is not None:
            warnings.simplefilter(action, category, lineno, append=append)
        yield messages
