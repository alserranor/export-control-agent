"""The agent loop: Claude asks for tools, we run them, until Claude answers or we hit the limit.

Written by hand on purpose (no framework): every step is visible and testable.
"""
import sys
import time
from dataclasses import dataclass, field

from agent import config
from agent.prompts import SYSTEM
from agent.tools import TOOLS, run_tool

DISCLAIMER = "Not a classification decision. Confirm with your export-control officer."


@dataclass
class AgentResult:
    answer: str
    flagged: bool = False
    flag_reasons: list = field(default_factory=list)
    tool_calls: list = field(default_factory=list)    # [{"name": ..., "input": {...}, "is_error": bool}]
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    stop: str = ""                                    # "end_turn", "tool_limit", "max_tokens", "refusal"...
    model: str = ""

    @property
    def cost_usd(self):
        return config.cost_usd(self.model or config.MODEL, self.input_tokens, self.output_tokens)


def run_agent(question, client=None, model=None, max_tool_calls=None, verbose=False):
    client = client or config.get_client()
    model = model or config.MODEL
    max_tool_calls = max_tool_calls or config.MAX_TOOL_CALLS
    result = AgentResult(answer="", model=model)
    messages = [{"role": "user", "content": question}]
    start = time.time()

    # TODO(session 1): this is the core of the project. Steps:
    #  1. loop: call client.messages.create(model=..., max_tokens=config.MAX_TOKENS, system=SYSTEM,
    #     tools=TOOLS, messages=messages)
    #  2. add response.usage.input_tokens / output_tokens to result
    #  3. append {"role": "assistant", "content": response.content} to messages
    #  4. if response.stop_reason != "tool_use": take the text blocks as the answer and stop
    #  5. otherwise, for EVERY tool_use block: run_tool(block.name, block.input), record it in
    #     result.tool_calls, record flag_for_review reasons, and build a tool_result block
    #     {"type": "tool_result", "tool_use_id": block.id, "content": text, "is_error": is_error}
    #  6. send ALL tool results back in ONE user message, then loop
    #  7. stop after max_tool_calls tool calls: set result.stop = "tool_limit", flag it for review
    raise NotImplementedError("session 1: write the loop")

    if result.stop == "refusal":
        result.answer = result.answer or "The model declined to answer. " + DISCLAIMER
    result.seconds = round(time.time() - start, 2)
    return result


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "What does EU 5A002 cover, and what's the US equivalent?"
    r = run_agent(question, verbose=True)
    print(r.answer)
    print(f"\n[{config.PROVIDER}/{config.MODEL} | {len(r.tool_calls)} tool calls | flagged={r.flagged} | "
          f"tokens {r.input_tokens}/{r.output_tokens} | ${r.cost_usd:.4f} | {r.seconds}s]")
