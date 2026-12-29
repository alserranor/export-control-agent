"""Check the set-up before a session, without calling any API (free).

    python scripts/check_setup.py
"""
import importlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
problems = []


def check(ok, good, bad):
    print(("  ok    " if ok else "  FIX   ") + (good if ok else bad))
    if not ok:
        problems.append(bad)


print("Python and packages")
check(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}",
      f"Python {sys.version.split()[0]} is too old: the anthropic SDK needs 3.10+. "
      "On a Mac: brew install python@3.12, then python3.12 -m venv .venv")
check(sys.prefix != sys.base_prefix, "running inside a virtual environment",
      "not in a virtual environment: run `source .venv/bin/activate` first")
for module in ("anthropic", "dotenv", "fastapi", "uvicorn", "pytest", "bs4", "lxml"):
    try:
        importlib.import_module(module)
        check(True, f"{module} installed", "")
    except ImportError:
        check(False, "", f"{module} missing: run `pip install -r requirements-dev.txt`")

print("Data")
for name in ("eu", "us"):
    path = ROOT / "data" / "entries" / f"{name}.jsonl"
    count = sum(1 for _ in open(path, encoding="utf-8")) if path.exists() else 0
    check(count > 300, f"{path.name}: {count} entries", f"{path.name} missing or short: run scripts/parse_sources.py")
questions = ROOT / "evals" / "questions.jsonl"
n = sum(1 for line in open(questions, encoding="utf-8") if line.strip()) if questions.exists() else 0
check(n >= 25, f"evals/questions.jsonl: {n} questions", "evals/questions.jsonl missing or short")

print("Settings (.env)")
check((ROOT / ".env").exists(), ".env found", ".env missing: cp .env.example .env")
from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")
provider = os.getenv("PROVIDER", "anthropic")
print(f"  info  PROVIDER={provider}, MODEL={os.getenv('MODEL', 'claude-haiku-5-5')}")
if provider == "anthropic":
    key = os.getenv("ANTHROPIC_API_KEY", "")
    check(key.startswith("sk-ant-") and key != "sk-ant-...", "ANTHROPIC_API_KEY set",
          "ANTHROPIC_API_KEY is empty or still the placeholder in .env")
else:
    check(bool(os.getenv("GCP_PROJECT_ID")), f"GCP_PROJECT_ID={os.getenv('GCP_PROJECT_ID')}",
          "GCP_PROJECT_ID missing in .env")
    adc = Path.home() / ".config" / "gcloud" / "application_default_credentials.json"
    check(adc.exists() or bool(os.getenv("GOOGLE_APPLICATION_CREDENTIALS")), "Google credentials found",
          "no Google credentials: run `gcloud auth application-default login`")
    try:
        importlib.import_module("google.auth")
        check(True, "google-auth installed (anthropic[vertex])", "")
    except ImportError:
        check(False, "", "google-auth missing: pip install 'anthropic[vertex]'")

print()
print("All good." if not problems else f"{len(problems)} thing(s) to fix before you start.")
sys.exit(1 if problems else 0)
