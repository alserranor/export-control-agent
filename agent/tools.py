"""The four tools Claude can call. Claude picks the tool; this file runs it against data/entries."""
import json
from functools import lru_cache

from agent.search import load, search

SNIPPET_CHARS = 300      # search results stay short: Claude asks for the full text with get_entry
ENTRY_CHARS = 6000       # some US entries are 15k+ characters; cap what goes back to Claude
COMPARE_CHARS = 3000     # per side, in compare_entries

# --- Tool definitions sent to Claude (name, description, JSON schema) -------------------------
TOOLS = [
    {
        "name": "search_entries",
        "description": "Keyword search over the EU and US control-list entries. Returns the best matches "
                       "with code, title and a short snippet. Use it first to find candidate entries.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Words describing the item, or a code like 5A002"},
                "regime": {"type": "string", "enum": ["EU", "US", "both"]},
                "limit": {"type": "integer", "description": "Number of results, 1 to 10"},
            },
            "required": ["query", "regime", "limit"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_entry",
        "description": "Full text of one control entry, with its version date and source file.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "regime": {"type": "string", "enum": ["EU", "US"]},
                "code": {"type": "string", "description": "Entry code, e.g. 2B001"},
            },
            "required": ["regime", "code"],
            "additionalProperties": False,
        },
    },
    {
        "name": "compare_entries",
        "description": "The EU and US entries with the same code, side by side, or 'no counterpart'.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"code": {"type": "string", "description": "Entry code, e.g. 5A002"}},
            "required": ["code"],
            "additionalProperties": False,
        },
    },
    {
        "name": "flag_for_review",
        "description": "Mark the answer as needing a human export-control classifier. Use when no entry "
                       "fits clearly, entries conflict, or the question is about licences or destinations.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"reason": {"type": "string"}},
            "required": ["reason"],
            "additionalProperties": False,
        },
    },
]


@lru_cache(maxsize=None)
def _index():
    """{(regime, code): entry} for fast lookups."""
    return {(e["regime"], e["code"]): e for e in load("both")}


def all_ids():
    """Every valid entry id, e.g. 'EU-2B001'. The evals use it to catch invented codes."""
    return {e["id"] for e in _index().values()}


# --- Tool handlers: each takes the tool input as keyword args and returns a dict ---------------
def search_entries(query, regime="both", limit=5):
    limit = max(1, min(int(limit), 10))
    hits = search(query, regime=regime, limit=limit)
    return {"results": [{"id": e["id"], "regime": e["regime"], "code": e["code"], "title": e["title"],
                         "snippet": e["text"][:SNIPPET_CHARS]} for e in hits]}


def get_entry(regime, code):
    # TODO(session 1): look the entry up in _index() with (regime.upper(), code.upper()).
    # If missing, return {"error": f"No {regime} entry {code}"} so Claude knows (never raise).
    # If found, return id, regime, code, title, version, source_file and the text cut to
    # ENTRY_CHARS, plus "truncated": True/False.
    raise NotImplementedError("session 1")


def compare_entries(code):
    # TODO(session 1): fetch ("EU", code) and ("US", code) from _index().
    # Return {"code": ..., "EU": {...} or "no counterpart", "US": {...} or "no counterpart"},
    # each side with id, title, version and text cut to COMPARE_CHARS.
    raise NotImplementedError("session 1")


def flag_for_review(reason):
    # The loop records the flag; the tool itself only confirms it.
    return {"flagged": True, "reason": reason}


HANDLERS = {"search_entries": search_entries, "get_entry": get_entry,
            "compare_entries": compare_entries, "flag_for_review": flag_for_review}


def run_tool(name, tool_input):
    """Run one tool and return (text for Claude, is_error). Errors go back to Claude, never crash the loop."""
    handler = HANDLERS.get(name)
    if handler is None:
        return f"Unknown tool {name}", True
    try:
        result = handler(**tool_input)
    except Exception as exc:                    # bad input from the model: tell it, let it retry
        return f"{type(exc).__name__}: {exc}", True
    return json.dumps(result, ensure_ascii=False), "error" in result
