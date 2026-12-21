"""Settings and the Claude client. Switch provider with PROVIDER=anthropic|vertex in .env."""
import os
from dotenv import load_dotenv

load_dotenv()

PROVIDER = os.getenv("PROVIDER", "anthropic")      # "anthropic" while building, "vertex" for the final demo
MODEL = os.getenv("MODEL", "claude-haiku-5-5")       # Haiku while building; claude-sonnet-5-5 for final evals
MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", "8"))
MAX_TOKENS = 4000

# USD per million tokens (input, output), Claude API list prices. Vertex AI prices differ: check
# cloud.google.com/vertex-ai/generative-ai/pricing before quoting a Vertex cost in the README.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}


def get_client():
    """Same messages.create() interface on both providers; only the constructor changes."""
    if PROVIDER == "vertex":
        from anthropic import AnthropicVertex          # pip install "anthropic[vertex]"
        return AnthropicVertex(project_id=os.environ["GCP_PROJECT_ID"],
                               region=os.getenv("GCP_REGION", "global"))
    import anthropic
    return anthropic.Anthropic()                        # reads ANTHROPIC_API_KEY from .env


def cost_usd(model, input_tokens, output_tokens):
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
