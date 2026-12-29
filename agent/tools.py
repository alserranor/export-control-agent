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
    # An unknown code is returned as an error dict, not raised: Claude reads it and searches again.
    e = _index().get((regime.upper(), code.strip().upper()))
    if e is None:
        return {"error": f"No {regime} entry {code}. Search first to find valid codes."}
    return {"id": e["id"], "regime": e["regime"], "code": e["code"], "title": e["title"],
            "version": e["version"], "source_file": e["source_file"],
            "text": e["text"][:ENTRY_CHARS], "truncated": len(e["text"]) > ENTRY_CHARS}


def compare_entries(code):
    # Both lists share the numbering (Wassenaar), so the same code is the natural counterpart.
    code = code.strip().upper()
    out = {"code": code}
    for regime in ("EU", "US"):
        e = _index().get((regime, code))
        out[regime] = "no counterpart" if e is None else {
            "id": e["id"], "title": e["title"], "version": e["version"],
            "text": e["text"][:COMPARE_CHARS], "truncated": len(e["text"]) > COMPARE_CHARS}
    return out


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
