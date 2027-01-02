"""Opt-in SQLAlchemy JSON column equality for ordinary replacement values."""
from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator

from a2a_value_receipt import differences


class TypedJSON(TypeDecorator):
    """Keep booleans distinct from numbers in ORM dirty checking.

    For ordinary JSON values only; SQLAlchemy's sentinels and SQL expressions
    use its normal comparison. This is not mutable container instrumentation.
    """
    impl = JSON
    cache_ok = True

    def compare_values(self, x, y):
        try:
            return not differences(x, y)
        except ValueError:
            return super().compare_values(x, y)

    def coerce_compared_value(self, op, value):
        # Retain JSON's special handling of index operands.
        return self.impl.coerce_compared_value(op, value)
