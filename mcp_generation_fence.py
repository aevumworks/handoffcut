"""Serialized caller-side MCP generation fence. Never retries uncertain work."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Admission:
    generation: int
    operation: str


class GenerationFence:
    """Use in one serialized owner. The caller must establish each connection.

    A transport failure invalidates all outstanding old-generation admissions.
    Even a new connection does not settle or authorize replay of prior work.
    """
    def __init__(self):
        self.generation = 0
        self.active = False
        self._states = {}
        self._pending = {}

    def connected(self):
        if self.active or self._pending:
            raise ValueError("settle old generation first")
        self.generation += 1
        self.active = True
        return self.generation

    def admit(self, operation):
        if not self.active or not isinstance(operation,str) or not operation or operation in self._states:
            raise ValueError("unavailable or previously admitted operation")
        token = Admission(self.generation, operation)
        self._states[operation] = "pending"
        self._pending[operation] = token
        return token

    def returned(self, token):
        if (not self.active or not isinstance(token, Admission)
                or token.generation != self.generation
                or self._pending.get(token.operation) is not token):
            return False
        del self._pending[token.operation]
        self._states[token.operation] = "returned"
        return True

    def disconnected(self):
        for op in self._pending:
            self._states[op] = "uncertain"
        self._pending.clear()
        self.active = False

    def receipt(self):
        return {"generation":self.generation,"connected":self.active,
                "returned":sorted(k for k,v in self._states.items() if v=="returned"),
                "uncertain":sorted(k for k,v in self._states.items() if v=="uncertain"),
                "pending":sorted(self._pending), "retry_authorized":False}
