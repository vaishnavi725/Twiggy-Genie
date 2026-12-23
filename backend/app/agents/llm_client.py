"""Provider-agnostic LLM client factory supporting Gemini and Groq via env vars."""

import logging
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def get_configured_llm_info() -> dict[str, Any]:
    """Return active LLM configuration metadata (never exposing API keys)."""
    s = get_settings()
    if s.llm_provider == "groq":
        return {
            "provider": "groq",
            "model": s.groq_model,
            "configured": bool(s.groq_api_key.strip()),
        }
    return {
        "provider": "gemini",
        "model": s.gemini_model,
        "configured": bool(s.gemini_api_key.strip()),
    }


def build_chat_model():
    """Instantiate LangChain chat model when an API key is configured, else return None."""
    s = get_settings()
    if s.llm_provider == "groq":
        if not s.groq_api_key.strip():
            return None
        from langchain_groq import ChatGroq

        return ChatGroq(
            api_key=s.groq_api_key,
            model=s.groq_model,
            temperature=0.0,
        )

    if not s.gemini_api_key.strip():
        return None
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        google_api_key=s.gemini_api_key,
        model=s.gemini_model,
        temperature=0.0,
    )
