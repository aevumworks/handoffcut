"""Emit a closed handoff fixture from the actual legacy Assistants SDK.

Only httpx2.MockTransport is used; no remote requests or tool execution.
Run with openai==3.76.1. A different SDK version may no longer reproduce
this information-loss case.
"""
import json
import warnings

import httpx2
import openai
from openai import AssistantEventHandler, OpenAI


def step(status):
    # Message-creation step, not a tool call or external effect.
    return {
        "id": "step_1", "object": "thread.run.step",
        "created_at": 1700000000, "run_id": "run_1",
        "assistant_id": "asst_1", "thread_id": "thread_1",
        "type": "message_creation", "status": status,
        "cancelled_at": 1700000001 if status == "cancelled" else None,
        "completed_at": 1700000001 if status == "completed" else None,
        "expired_at": 1700000001 if status == "expired" else None,
        "failed_at": 1700000001 if status == "failed" else None,
        "last_error": {"code": "server_error", "message": "fixture"}
        if status == "failed" else None,
        "step_details": {
            "type": "message_creation",
            "message_creation": {"message_id": "msg_1"},
        },
        "usage": None, "metadata": {},
    }


class Record(AssistantEventHandler):
    def __init__(self):
        super().__init__()
        self.terminal = None

    def on_run_step_done(self, run_step):
        self.terminal = run_step.status


def case(status):
    events = [("thread.run.step.created", step("in_progress"))]
    if status != "unsettled":
        events.append(("thread.run.step." + status, step(status)))
    # A deliberately scoped stream: the decision receives final *step*
    # status, not final run status or any external side-effect receipt.
    sse = "".join(
        f"event: {name}\ndata: {json.dumps(data)}\n\n"
        for name, data in events
    ).encode()
    transport = httpx2.MockTransport(
        lambda _: httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, content=sse
        )
    )
    handler = Record()
    with OpenAI(api_key="fixture", http_client=httpx2.Client(transport=transport)) as client:
        with client.beta.threads.runs.stream(
            thread_id="thread_1", assistant_id="asst_1", event_handler=handler
        ) as stream:
            stream.until_done()
            final, = stream.get_final_run_steps()
    observed = handler.terminal or "unsettled"
    assert observed == status, (observed, status)
    return {
        "id": status,
        "handoff": "step status: " + final.status,
        "facts": {"terminal_event": observed},
        "allow": ["classify:" + status],
    }


def main():
    if openai.__version__ != "3.76.1":
        raise SystemExit("This evidence fixture requires openai==3.76.1")
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    cases = [case(s) for s in ("completed", "failed", "expired", "cancelled", "unsettled")]
    print(json.dumps({"costs": {"terminal_event": 1}, "cases": cases}, indent=2))


if __name__ == "__main__":
    main()
