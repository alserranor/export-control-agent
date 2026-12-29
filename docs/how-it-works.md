# How it works: one question, step by step

Written for someone new to Python. We follow one real question through the code:

> **"How do the EU and US entries for 9A012 drones differ?"**

The tool outputs below are real (run on the data in this repo). What Claude decides at each step
is a typical run, shown to explain the flow: run `python -m agent.loop "..."` to see your own.

## The idea in one sentence

Claude never reads the regulations itself. It can only ask four small tools for entries, so every code
it cites comes from a real, dated entry, and the evals can check that automatically.

## Five Python words you'll see

| Word | Meaning here |
|---|---|
| **function** (`def get_entry(regime, code):`) | A named block of code that takes inputs and `return`s an output |
| **dict** (`{"code": "9A012", "EU": ...}`) | A set of labelled values, like a form with fields. `d["code"]` reads one |
| **list** (`[a, b, c]`) | Values in order. `for x in my_list:` goes through them one by one |
| **`while True:` … `break`** | Repeat forever, until `break` jumps out |
| **dataclass** (`AgentResult`) | A dict with fixed, named fields: the agent's report card for one question |

## Step 0: before any question, the data

`scripts/parse_sources.py` turned the official EU and US texts into one line per entry in
`data/entries/eu.jsonl` and `us.jsonl` (382 EU, 558 US). Each line is a dict:
`{"id": "EU-9A012", "code": "9A012", "title": "...", "text": "...", "version": "2026-09-21"}`.

In `agent/tools.py`, `_index()` loads them once into a big dict keyed by `(regime, code)`:
`_index()[("EU", "9A012")]` gives the EU drone entry instantly. Both tools below use it.

## Step 1: `run_agent` starts (agent/loop.py)

```python
result = AgentResult(answer="", model=model)          # empty report card
messages = [{"role": "user", "content": question}]   # the conversation so far: just the question
```

`messages` is a list that grows as the conversation goes on. The Claude API remembers nothing
between calls, so we send the whole list every time.

## Step 2: first call to Claude

```python
response = client.messages.create(model=model, max_tokens=config.MAX_TOKENS,
                                  system=SYSTEM, tools=TOOLS, messages=messages)
```

We send three things: the **rules** (`SYSTEM` in `agent/prompts.py`: cite everything, flag licensing
questions...), the **tool menu** (`TOOLS`: four tools, each with a name, a description and the inputs it
takes), and the **conversation**. Claude reads the menu and decides. Here it asks for one tool:

```
stop_reason = "tool_use"
content = [ tool_use(id="toolu_01...", name="compare_entries", input={"code": "9A012"}) ]
```

We add the tokens used to the report card (that's how cost is measured), then save Claude's turn:
`messages.append({"role": "assistant", "content": response.content})`.

## Step 3: is Claude done?

```python
if response.stop_reason != "tool_use":   # no tool request means this is the final answer
    ...
    break
```

Not yet: Claude asked for a tool. Next, the **guardrail**: if this turn would push us past 8 tool calls
for one question, we stop, flag the question for a human, and don't pay for a runaway loop.
We're at 0 + 1, so we continue.

## Step 4: run the tool

```python
text, is_error = run_tool(block.name, block.input)    # run_tool("compare_entries", {"code": "9A012"})
```

`run_tool` finds the function by name in `HANDLERS` and calls `compare_entries(code="9A012")`:

```python
def compare_entries(code):
    code = code.strip().upper()                       # " 9a012" -> "9A012": tolerate sloppy input
    out = {"code": code}
    for regime in ("EU", "US"):                       # same code on both lists (both come from Wassenaar)
        e = _index().get((regime, code))              # .get returns None if missing, instead of crashing
        out[regime] = "no counterpart" if e is None else {
            "id": e["id"], "title": e["title"], "version": e["version"],
            "text": e["text"][:COMPARE_CHARS], "truncated": len(e["text"]) > COMPARE_CHARS}
    return out
```

Real result (shortened):

```
{"code": "9A012",
 "EU": {"id": "EU-9A012", "version": "2026-09-21", "text": "\"Unmanned aerial vehicles\" ... a. ... 'endurance' greater
        than or equal to 30 minutes but less than 1 hour ... wind gusts ... 46,3 km/h ... or 2. ... 1 hour or greater", ...},
 "US": {"id": "US-9A012", "version": "2026-10-29", "text": "... a.1. A maximum 'endurance' less than 3 hours;
        a.2. ... 3 hours or greater; a.3. ... incorporating items specified in ECCN 6A003 ...", ...}}
```

`[:COMPARE_CHARS]` keeps the first 3,000 characters of each text. Some entries are 45,000 characters;
sending all of it costs more and buries the useful part. `"truncated": true` tells Claude there's more,
and it can ask `get_entry` for up to 6,000.

`run_tool` turns the dict into text (JSON) and never lets an error crash the loop. Ask for a code that
doesn't exist and you get, for real: `{"error": "No EU entry 9Z999. Search first to find valid codes."}`
with `is_error = True`. Claude reads that and searches again, like a person would.

## Step 5: send the result back

```python
tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": text, "is_error": is_error})
messages.append({"role": "user", "content": tool_results})
```

`tool_use_id` ties the result to Claude's request (`toolu_01...`). If Claude asked for three tools at
once, all three results go back together in one message. Then the `while True:` loop goes round again.

## Step 6: second call, the answer

Claude now has both texts and writes something like:

> Both lists cover out-of-sight drones under 9A012, but the US goes much further. The EU controls them
> only with an endurance of 30 minutes to 1 hour plus 46.3 km/h gust tolerance, or 1 hour or more
> [EU 9A012, 2026-09-21]. The US covers them at any endurance (a.1 under 3 hours, a.2 3 hours or more), and
> also drones carrying certain cameras, lasers or inertial systems [US 9A012, 2026-10-29].
> Not a classification decision. Confirm with your export-control officer.

`stop_reason` is now `"end_turn"`, so Step 3 takes the text as `result.answer` and `break`s.
The report card goes back: answer, 1 tool call, not flagged, tokens, cost, seconds.

## Step 7: how the evals mark it

`evals/run_evals.py` finds every `EU 9A012`-style code in the answer. This question expects
`EU-9A012` and `US-9A012`, both cited: a hit. Any cited code that doesn't exist in the data counts
as invented (target: 0). Out-of-scope questions must be flagged; "coffee machine" must cite nothing.

## The other two tools, briefly

- **`search_entries`**: keyword search (`agent/search.py`) that returns the top codes, titles and a
  300-character snippet. Claude uses it when the question describes an item instead of naming a code.
- **`flag_for_review`**: does nothing but record "a human should look at this", with a reason.
