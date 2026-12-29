"""Settings and the Claude client. Switch provider with PROVIDER=anthropic|vertex in .env."""
import os
from dotenv import load_dotenv

load_dotenv()

PROVIDER = os.getenv("PROVIDER", "anthropic")      # "anthropic" while building, "vertex" for the final demo
MODEL = os.getenv("MODEL", "claude-haiku-5-5")       # Haiku while building; claude-sonnet-5-6 for final evals
MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", "8"))
MAX_TOKENS = 4000

# USD per million tokens (input, output): Claude API list prices, checked 29 Dec 2026 on
# platform.claude.com/docs/en/about-claude/pricing (Haiku: prompts up to 100k tokens).
# Google sets Vertex AI prices: check cloud.google.com/vertex-ai/generative-ai/pricing#claude-models
# before quoting a Vertex cost in the README.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5-6": (2.00, 10.00),
}


def get_client():
    """Same messages.create() interface on both providers; only the constructor changes."""
    if PROVIDER == "vertex":
        from anthropic import AnthropicVertex          # pip install "anthropic[vertex]"
        return AnthropicVertex(project_id=os.environ["GCP_PROJECT_ID"],
                               region=os.getenv("GCP_REGION", "global"))
    import anthropic
    if not (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")):
        raise SystemExit("No ANTHROPIC_API_KEY found. Copy .env.example to .env and paste your key, "
                         "or set PROVIDER=vertex to use Google Cloud instead.")
    return anthropic.Anthropic()                        # reads ANTHROPIC_API_KEY from .env


def cost_usd(model, input_tokens, output_tokens):
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
