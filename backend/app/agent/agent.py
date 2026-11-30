"""Tool-using agent loop with streaming trace events."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from app.agent.llm import LLMClient
from app.agent.tools import TOOL_SCHEMAS, ToolExecutor

SYSTEM_PROMPT = """You are RepoPulse, an autonomous bug investigator.

You are given a repository and a bug report. Use the tools to inspect the code:
- list_files: see repository structure
- search_code: structural / regex / symbol search
- semantic_search: find relevant code by meaning
- read_file: read exact file contents with line numbers

Rules:
- Only cite files and line ranges you have actually read with `read_file`.
- Never invent file names, code, or line numbers. Gather evidence with tools first.
- Keep investigating until you can explain the root cause with concrete evidence.
- When confident, stop calling tools and answer.

Respond with a JSON object:
{
  "root_cause": "...",
  "evidence": [{"file": "...", "start_line": 1, "end_line": 2, "note": "..."}],
  "suggested_patch": "unified diff or precise change, grounded in read code",
  "summary": "..."
}
"""


@dataclass
class AgentEvent:
    """A streamed trace event (serialized to SSE)."""

    kind: str  # "start" | "reasoning" | "tool_call" | "tool_result" | "final" | "error"
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class FinalAnswer:
    root_cause: str | None = None
    suggested_patch: str | None = None
    summary: str | None = None
    evidence: list[dict[str, Any]] = field(default_factory=list)
    raw: str | None = None


def _parse_final(content: str | None) -> FinalAnswer:
    ans = FinalAnswer(raw=content)
    if not content:
        return ans
    text = content.strip()
    # try to extract a JSON object from a fenced block or raw text
    if text.startswith("```"):
        text = text.strip("`")
        if text.lstrip().lower().startswith("json"):
            text = text.lstrip()[4:]
    try:
        start = text.index("{")
        end = text.rindex("}")
        obj = json.loads(text[start : end + 1])
    except (ValueError, json.JSONDecodeError):
        ans.summary = content
        return ans
    ans.root_cause = obj.get("root_cause")
    ans.suggested_patch = obj.get("suggested_patch")
    ans.summary = obj.get("summary")
    ans.evidence = obj.get("evidence") or []
    return ans


class Agent:
    """Autonomous tool-calling agent."""

    def __init__(
        self,
        llm: LLMClient,
        executor: ToolExecutor,
        max_iterations: int = 12,
        system_prompt: str = SYSTEM_PROMPT,
        model: str | None = None,
    ) -> None:
        self.llm = llm
        self.executor = executor
        self.max_iterations = max_iterations
        self.system_prompt = system_prompt
        self.model = model

    async def run(
        self,
        bug_report: str,
        repo_path: str,
        repository_id: str | None = None,
    ) -> AsyncIterator[AgentEvent]:
        """Run the agent loop, yielding trace events; final event kind='final'."""
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"Repository location: {repo_path}\n"
                    f"Bug report:\n{bug_report}\n\n"
                    "Investigate using the tools, then produce the JSON answer."
                ),
            },
        ]

        yield AgentEvent("start", {"bug_report": bug_report, "repo_path": repo_path, "repository_id": repository_id})

        try:
            for iteration in range(self.max_iterations):
                response = await self.llm.chat_with_tools(messages, TOOL_SCHEMAS, model=self.model)

                if response.content and response.tool_calls:
                    yield AgentEvent("reasoning", {"content": response.content, "iteration": iteration})

                if not response.tool_calls:
                    answer = _parse_final(response.content)
                    yield AgentEvent(
                        "final",
                        {
                            "root_cause": answer.root_cause,
                            "suggested_patch": answer.suggested_patch,
                            "summary": answer.summary,
                            "evidence": answer.evidence,
                            "raw": answer.raw,
                            "iterations": iteration + 1,
                        },
                    )
                    return

                # assistant message carrying tool calls
                messages.append(
                    {
                        "role": "assistant",
                        "content": response.content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                            }
                            for tc in response.tool_calls
                        ],
                    }
                )

                for tc in response.tool_calls:
                    yield AgentEvent(
                        "tool_call", {"id": tc.id, "name": tc.name, "arguments": tc.arguments, "iteration": iteration}
                    )

                    result = await self.executor.execute(tc.name, tc.arguments)

                    yield AgentEvent(
                        "tool_result",
                        {"id": tc.id, "name": tc.name, "result": result, "iteration": iteration},
                    )

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "name": tc.name,
                            "content": json.dumps(result, default=str),
                        }
                    )

            # iteration cap reached
            yield AgentEvent(
                "final",
                {
                    "root_cause": None,
                    "summary": "iteration limit reached",
                    "truncated": True,
                    "iterations": self.max_iterations,
                },
            )
        except Exception as exc:  # noqa: BLE001 - surface errors as a trace event
            yield AgentEvent("error", {"message": str(exc)})
