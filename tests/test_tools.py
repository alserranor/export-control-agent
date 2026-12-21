"""Offline tests: no API calls, no cost. Run: pytest -q"""
import json

import pytest

from agent.tools import TOOLS, all_ids, compare_entries, get_entry, run_tool, search_entries


def test_tool_schemas_are_strict():
    for tool in TOOLS:
        assert tool["input_schema"]["additionalProperties"] is False
        assert set(tool["input_schema"]["required"]) == set(tool["input_schema"]["properties"])


def test_search_finds_machine_tools():
    codes = [r["code"] for r in search_entries("machine tools for removing or cutting metals", "EU", 5)["results"]]
    assert "2B001" in codes


@pytest.mark.xfail(reason="known search weakness: remove this mark once fixed")
def test_search_ranks_2b001_for_plain_description():
    # Known weakness (Dec 2026): "machine tool positioning accuracy" puts 2B001 9th, behind 2B201.
    # Session 1 stretch: improve agent/search.py until this passes, then keep it as a regression test.
    codes = [r["code"] for r in search_entries("machine tool positioning accuracy", "EU", 5)["results"]]
    assert "2B001" in codes


def test_get_entry_found_and_missing():
    e = get_entry("EU", "2b001")
    assert e["id"] == "EU-2B001" and e["version"] and e["text"]
    assert "error" in get_entry("EU", "9Z999")


def test_get_entry_caps_long_text():
    e = get_entry("US", "5A002")
    assert len(e["text"]) <= 6000 and e["truncated"] is True


def test_compare_both_sides():
    c = compare_entries("5A002")
    assert c["EU"]["id"] == "EU-5A002" and c["US"]["id"] == "US-5A002"


def test_compare_no_counterpart():
    c = compare_entries("0A501")          # US-only firearms entry
    assert c["EU"] == "no counterpart" and c["US"]["id"] == "US-0A501"


def test_run_tool_reports_errors_instead_of_raising():
    text, is_error = run_tool("get_entry", {"regime": "EU"})            # missing "code"
    assert is_error and "TypeError" in text
    text, is_error = run_tool("no_such_tool", {})
    assert is_error
    text, is_error = run_tool("get_entry", {"regime": "EU", "code": "3A001"})
    assert not is_error and json.loads(text)["code"] == "3A001"


def test_all_ids():
    ids = all_ids()
    assert "EU-2B001" in ids and "US-5A002" in ids and len(ids) > 800
