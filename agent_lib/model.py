"""Model builder (given dependency, do not edit).

Reads connection settings from environment (see .env.example) and returns a
chat model. Defaults target Yandex Cloud AI Studio.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()


def build_model() -> ChatOpenAI:
    base_url = os.environ.get("AGENT_BASE_URL", "https://llm.api.cloud.yandex.net/v1")
    api_key = os.environ.get("AGENT_API_KEY", "")
    folder = os.environ.get("AGENT_FOLDER_ID")
    default_model = f"gpt://{folder}/gpt-oss-120b/latest" if folder else "gpt-oss-120b"
    model = os.environ.get("AGENT_MODEL", default_model)
    if not api_key:
        raise RuntimeError("AGENT_API_KEY is not set — copy .env.example to .env and fill it.")
    return ChatOpenAI(
        model=model,
        base_url=base_url,
        api_key=api_key,
        temperature=0.0,
        timeout=60,
        max_retries=0,
        default_headers={"x-folder-id": folder} if folder else None,
    )
