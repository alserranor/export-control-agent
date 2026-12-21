"""Tests the agent loop with a fake Claude client: free, fast, and no network."""
from types import SimpleNamespace as NS

from agent.loop import run_agent


def text(t):
    return NS(type="text", text=t)


def tool_use(id_, name, input_):
    return NS(type="tool_use", id=id_, name=name, input=input_)


def response(stop_reason, *content):
    return NS(stop_reason=stop_reason, content=list(content), usage=NS(input_tokens=100, output_tokens=20))


class FakeClient:
    """Plays back scripted responses and records every request."""

    def __init__(self, *responses):
        self.responses, self.requests = list(responses), []
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.responses.pop(0)


def test_one_tool_then_answer():
    client = FakeClient(
        response("tool_use", text("Let me look."), tool_use("t1", "get_entry", {"regime": "EU", "code": "3A001"})),
        response("end_turn", text("3A001 covers electronic components [EU 3A001, 2026-09-21].")),
    )
    r = run_agent("What does EU 3A001 cover?", client=client, model="fake")
    assert "EU 3A001" in r.answer and r.stop == "end_turn"
    assert [c["name"] for c in r.tool_calls] == ["get_entry"]
    assert r.input_tokens == 200 and r.output_tokens == 40
    last = client.requests[1]["messages"][-1]          # tool result went back to Claude
    assert last["role"] == "user" and last["content"][0]["tool_use_id"] == "t1"


def test_parallel_tool_calls_go_back_in_one_message():
    client = FakeClient(
        response("tool_use", tool_use("a", "get_entry", {"regime": "EU", "code": "5A002"}),
                 tool_use("b", "get_entry", {"regime": "US", "code": "5A002"})),
        response("end_turn", text("done")),
    )
    run_agent("compare 5A002", client=client, model="fake")
    results = client.requests[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["a", "b"]


def test_flag_is_recorded():
    client = FakeClient(
        response("tool_use", tool_use("f", "flag_for_review", {"reason": "destination question"})),
        response("end_turn", text("I can't advise on destinations.")),
    )
    r = run_agent("Can I ship this to Russia?", client=client, model="fake")
    assert r.flagged and r.flag_reasons == ["destination question"]


def test_tool_limit_stops_the_loop():
    looping = [response("tool_use", tool_use(f"t{i}", "search_entries",
                                             {"query": "x", "regime": "both", "limit": 1})) for i in range(20)]
    client = FakeClient(*looping)
    r = run_agent("loop forever", client=client, model="fake", max_tool_calls=3)
    assert r.stop == "tool_limit" and r.flagged and len(r.tool_calls) == 3


def test_tool_error_is_sent_back_not_raised():
    client = FakeClient(
        response("tool_use", tool_use("e", "get_entry", {"regime": "EU", "code": "9Z999"})),
        response("end_turn", text("No matching entry found.")),
    )
    r = run_agent("bad code", client=client, model="fake")
    assert r.tool_calls[0]["is_error"] is True
    assert client.requests[1]["messages"][-1]["content"][0]["is_error"] is True
