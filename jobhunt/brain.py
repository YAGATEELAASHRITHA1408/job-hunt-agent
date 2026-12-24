"""The AI connection. The rest of the program only ever calls brain.ask(prompt),
so switching between Claude and a local Ollama model is a one-line setting."""

from __future__ import annotations

import requests

from .config import FatalError, Settings, is_missing

SYSTEM_PROMPT = (
    "You are a careful, honest career assistant helping a job seeker in India. "
    "You only use facts that are in the candidate's resume and never invent "
    "experience, skills, degrees, companies or numbers."
)

# US dollars per million tokens (input, output), from
# https://platform.claude.com/docs/en/about-claude/pricing
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """Cost in US dollars, or None for a model we don't have prices for."""
    price = PRICES.get(model)
    if price is None:
        return None
    return (input_tokens * price[0] + output_tokens * price[1]) / 1_000_000


class Brain:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.provider = settings.ai_provider
        self.input_tokens = 0
        self.output_tokens = 0
        self.client = None

        if self.provider == "claude":
            if is_missing(settings.anthropic_api_key):
                raise FatalError(
                    "No Claude API key found. Paste it into config.env as ANTHROPIC_API_KEY=...\n"
                    "(Or set AI_PROVIDER=ollama to use a free local model instead.)"
                )
            try:
                import anthropic
            except ImportError:
                raise FatalError("The 'anthropic' package is missing. Run: pip install -r requirements.txt") from None
            self.anthropic = anthropic
            self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    @property
    def name(self) -> str:
        if self.provider == "claude":
            return self.settings.claude_model
        return f"Ollama {self.settings.ollama_model}"

    def ask(self, prompt: str, max_tokens: int = 700, want_json: bool = False) -> str:
        if self.provider == "ollama":
            return self._ask_ollama(prompt, want_json)
        return self._ask_claude(prompt, max_tokens)

    def _ask_claude(self, prompt: str, max_tokens: int) -> str:
        anthropic = self.anthropic
        try:
            message = self.client.messages.create(
                model=self.settings.claude_model,
                max_tokens=max_tokens,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.AuthenticationError:
            raise FatalError("Claude rejected your API key. Create a new key and paste it into config.env.") from None
        except anthropic.APIConnectionError:
            raise FatalError("Couldn't reach Claude. Check your internet connection and try again.") from None
        except anthropic.NotFoundError:
            raise FatalError(f"Claude doesn't know the model '{self.settings.claude_model}'. "
                             "Check CLAUDE_MODEL in config.env.") from None
        except anthropic.APIStatusError as err:
            if "credit" in str(err).lower():
                raise FatalError("Your Claude account is out of credits. "
                                 "Add credits under Billing at platform.claude.com.") from None
            raise
        self.input_tokens += message.usage.input_tokens
        self.output_tokens += message.usage.output_tokens
        return "".join(block.text for block in message.content if block.type == "text")

    def _ask_ollama(self, prompt: str, want_json: bool) -> str:
        body = {
            "model": self.settings.ollama_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
        }
        if want_json:
            body["format"] = "json"  # Ollama then forces the reply to be valid JSON
        try:
            resp = requests.post(f"{self.settings.ollama_url}/api/chat", json=body, timeout=600)
        except requests.ConnectionError:
            raise FatalError("Can't reach Ollama. Open the Ollama app (or run: ollama serve) and try again.") from None
        if resp.status_code == 404:
            model = self.settings.ollama_model
            raise FatalError(f"Ollama doesn't have the model '{model}'. Run: ollama pull {model}")
        resp.raise_for_status()
        return resp.json()["message"]["content"]

    def cost_summary(self) -> str:
        if self.provider != "claude":
            return "AI cost: free (local Ollama model)"
        total = self.input_tokens + self.output_tokens
        dollars = estimate_cost(self.settings.claude_model, self.input_tokens, self.output_tokens)
        if dollars is None:
            return f"AI usage: {total:,} tokens"
        return f"AI usage: {total:,} tokens, about ${dollars:.3f} (US dollars)"
