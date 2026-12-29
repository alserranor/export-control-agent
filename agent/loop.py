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

    while True:
        # 1. Ask Claude. It sees the question, the rules and the tool list, never the regulation text.
        response = client.messages.create(model=model, max_tokens=config.MAX_TOKENS, system=SYSTEM,
                                          tools=TOOLS, messages=messages)
        result.input_tokens += response.usage.input_tokens
        result.output_tokens += response.usage.output_tokens
        # 2. Keep Claude's whole turn (text, tool calls, thinking) in the history: the API is stateless.
        messages.append({"role": "assistant", "content": response.content})

        # 3. No tool call means Claude has answered (or stopped for another reason we record).
        if response.stop_reason != "tool_use":
            result.answer = "\n".join(b.text for b in response.content if b.type == "text").strip()
            result.stop = response.stop_reason
            break

        calls = [b for b in response.content if b.type == "tool_use"]
        # 4. Guardrail: never run more than max_tool_calls tools for one question (cost and loops).
        if len(result.tool_calls) + len(calls) > max_tool_calls:
            result.answer = "Stopped: too many tool calls without an answer. " + DISCLAIMER
            result.stop = "tool_limit"
            result.flagged = True
            result.flag_reasons.append("tool-call limit reached")
            break

        # 5. Run every tool Claude asked for. Errors go back as results, so Claude can recover.
        tool_results = []
        for block in calls:
            text, is_error = run_tool(block.name, block.input)
            result.tool_calls.append({"name": block.name, "input": block.input, "is_error": is_error})
            if block.name == "flag_for_review":
                result.flagged = True
                result.flag_reasons.append(block.input.get("reason", ""))
            if verbose:
                print(f"  -> {block.name}({block.input}){'  ERROR' if is_error else ''}", file=sys.stderr)
            tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                 "content": text, "is_error": is_error})
        # 6. All results go back in ONE user message, matched to the calls by tool_use_id. Then loop.
        messages.append({"role": "user", "content": tool_results})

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
