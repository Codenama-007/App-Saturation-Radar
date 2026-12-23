import os
import httpx
from langchain_core.messages import AIMessage
from langchain_groq import ChatGroq

if not os.getenv("GROQ_API_KEY"):
    raise RuntimeError("GROQ_API_KEY is not set")

if not os.getenv("OPENROUTER_API_KEY"):
    raise RuntimeError("OPENROUTER_API_KEY is not set")

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct")

complex_llm = ChatGroq(
    model=GROQ_MODEL,
    temperature=0,
    max_retries=int(os.getenv("GROQ_MAX_RETRIES", "4")),
    timeout=float(os.getenv("GROQ_TIMEOUT", "60")),
)

class OpenRouterChat:
    """Minimal OpenRouter chat client using httpx (avoids langchain-openrouter hang)."""

    def __init__(self, model: str, api_key: str, timeout: float = 30.0):
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def invoke(self, prompt: str) -> AIMessage:
        resp = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "messages": [{"role": "user", "content": prompt}], "temperature": 0},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return AIMessage(content=content or "")


lightweight_llm = OpenRouterChat(
    model=OPENROUTER_MODEL,
    api_key=os.getenv("OPENROUTER_API_KEY"),
    timeout=float(os.getenv("OPENROUTER_TIMEOUT", "30")),
)

# Backwards-compatible alias for any callers importing `llm`
llm = complex_llm


def get_llm(model: str | None = None):
    """Return the LLM instance matching the user-selected model."""
    if model == OPENROUTER_MODEL:
        return lightweight_llm
    return complex_llm

print(f"[llm] Complex (Groq): {GROQ_MODEL} | Lightweight (OpenRouter): {OPENROUTER_MODEL}")
