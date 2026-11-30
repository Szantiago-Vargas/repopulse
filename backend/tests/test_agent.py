"""Agent loop tests with mocked LLM + mocked tools."""

from __future__ import annotations

from app.agent.agent import Agent, AgentEvent
from app.agent.llm import LLMResponse, ToolCall


class FakeLLM:
    """Scripted mocked LLM."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self.responses = list(responses)
        self.seen_messages: list[list[dict]] = []

    async def chat_with_tools(self, messages, tools, model=None):  # noqa: ANN001,ANN201
        self.seen_messages.append(list(messages))
        assert tools, "tools must be provided"
        return self.responses.pop(0)


class FakeExecutor:
    def __init__(self, results: dict | None = None) -> None:
        self.results = results or {}
        self.calls: list[tuple[str, dict]] = []

    async def execute(self, name: str, arguments: dict) -> dict:
        self.calls.append((name, arguments))
        return self.results.get(name, {"ok": True})


def _final_json(root_cause: str = "null deref") -> LLMResponse:
    return LLMResponse(
        content='{"root_cause": "'
        + root_cause
        + '", "suggested_patch": "add null check", "summary": "fixed", "evidence": []}'
    )


async def _collect(agent: Agent, bug: str = "it crashes") -> list[AgentEvent]:
    return [e async for e in agent.run(bug, "/srv/repo", "rid")]


async def test_simple_answer_without_tools() -> None:
    llm = FakeLLM([_final_json()])
    events = await _collect(Agent(llm, FakeExecutor()))
    kinds = [e.kind for e in events]
    assert kinds[0] == "start"
    assert kinds[-1] == "final"
    assert "tool_call" not in kinds
    final = events[-1].data
    assert final["root_cause"] == "null deref"
    assert final["suggested_patch"] == "add null check"


async def test_tool_call_then_final() -> None:
    llm = FakeLLM(
        [
            LLMResponse(tool_calls=[ToolCall(id="1", name="read_file", arguments={"file_path": "src/main.rs"})]),
            _final_json("off-by-one"),
        ]
    )
    executor = FakeExecutor(results={"read_file": {"content": "line1", "file_path": "src/main.rs"}})
    events = await _collect(Agent(llm, executor))

    kinds = [e.kind for e in events]
    assert kinds == ["start", "tool_call", "tool_result", "final"]

    tool_call = events[1].data
    assert tool_call["name"] == "read_file"
    assert tool_call["arguments"]["file_path"] == "src/main.rs"

    tool_result = events[2].data
    assert tool_result["name"] == "read_file"
    assert tool_result["result"]["content"] == "line1"

    assert executor.calls == [("read_file", {"file_path": "src/main.rs"})]
    assert events[-1].data["root_cause"] == "off-by-one"


async def test_multiple_tool_calls_in_one_turn() -> None:
    llm = FakeLLM(
        [
            LLMResponse(
                tool_calls=[
                    ToolCall(id="a", name="list_files", arguments={}),
                    ToolCall(id="b", name="search_code", arguments={"query": "x"}),
                ]
            ),
            _final_json(),
        ]
    )
    executor = FakeExecutor()
    events = await _collect(Agent(llm, executor))
    names = [e.data.get("name") for e in events if e.kind in ("tool_call", "tool_result")]
    assert names == ["list_files", "list_files", "search_code", "search_code"]
    assert executor.calls[0][0] == "list_files"
    assert executor.calls[1][0] == "search_code"


async def test_tool_result_appended_as_tool_message() -> None:
    llm = FakeLLM([LLMResponse(tool_calls=[ToolCall(id="1", name="list_files", arguments={})]), _final_json()])
    await _collect(Agent(llm, FakeExecutor()))
    # second LLM call should include the assistant tool_calls + tool result
    second = llm.seen_messages[1]
    assert any(m["role"] == "assistant" and m.get("tool_calls") for m in second)
    assert any(m["role"] == "tool" and m.get("tool_call_id") == "1" for m in second)


async def test_iteration_cap() -> None:
    # LLM always asks for a tool -> never finishes
    class AlwaysTool(FakeLLM):
        async def chat_with_tools(self, messages, tools, model=None):  # noqa: ANN001,ANN201
            return LLMResponse(tool_calls=[ToolCall(id="x", name="list_files", arguments={})])

    events = await _collect(Agent(AlwaysTool([]), FakeExecutor(), max_iterations=3))
    assert events[-1].kind == "final"
    assert events[-1].data["truncated"] is True
    assert events[-1].data["iterations"] == 3
    assert len([e for e in events if e.kind == "tool_call"]) == 3


async def test_llm_error_becomes_error_event() -> None:
    class BoomLLM(FakeLLM):
        async def chat_with_tools(self, messages, tools, model=None):  # noqa: ANN001,ANN201
            raise RuntimeError("llm down")

    events = await _collect(Agent(BoomLLM([]), FakeExecutor()))
    assert events[-1].kind == "error"
    assert events[-1].data["message"] == "llm down"


async def test_reasoning_event_emitted_when_content_present() -> None:
    llm = FakeLLM(
        [
            LLMResponse(content="thinking...", tool_calls=[ToolCall(id="1", name="list_files", arguments={})]),
            _final_json(),
        ]
    )
    events = await _collect(Agent(llm, FakeExecutor()))
    assert any(e.kind == "reasoning" and e.data["content"] == "thinking..." for e in events)


async def test_final_answer_parsing_from_fenced_json() -> None:
    fenced = '```json\n{"root_cause": "x", "suggested_patch": "y"}\n```'
    events = await _collect(Agent(FakeLLM([LLMResponse(content=fenced)]), FakeExecutor()))
    assert events[-1].data["root_cause"] == "x"
    assert events[-1].data["suggested_patch"] == "y"


async def test_final_non_json_becomes_summary() -> None:
    events = await _collect(Agent(FakeLLM([LLMResponse(content="could not find it")]), FakeExecutor()))
    assert events[-1].data["summary"] == "could not find it"
    assert events[-1].data["root_cause"] is None
