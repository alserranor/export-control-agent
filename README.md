# Export-control agent

A Python tool that answers dual-use export-control questions from the public EU and US control lists, and cites the exact entry and version behind each claim. It suggests entries for a person to check. It never makes the classification decision.

**Status, December 2026:** search and single cited answers work. The tool-using agent loop is next, followed by a scored run of 25 test questions. There are no evaluation results yet.

## What works today

- **Data:** 940 control entries parsed from the official texts (382 EU, 558 US)
- **Search:** keyword search across both lists
- **Answers:** Claude answers only from the entries found, cites them, and recommends a human review when none clearly fits

## Try it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m agent.search "5A002 encryption"        # no API key needed

echo "ANTHROPIC_API_KEY=your-key" > .env
python -m agent.ask "What does EU 5A002 cover?"
```

## Sources

[Regulation (EU) 2021/821](https://eur-lex.europa.eu/eli/reg/2021/821), Annex I, and [US EAR Part 774](https://www.ecfr.gov/current/title-15/subtitle-B/chapter-VII/subchapter-C/part-774). Versions are in [data/SOURCES.md](data/SOURCES.md). The official texts prevail. Not legal advice.
