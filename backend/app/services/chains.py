from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate

# Optional dependency: tests and local runs shouldn't fail just because
# `langchain_google_genai` isn't compatible with the installed langchain version.
try:
    from langchain_google_genai import ChatGoogleGenerativeAI  # type: ignore
except Exception:  # noqa: BLE001
    ChatGoogleGenerativeAI = None  # type: ignore

from app.config import settings
from app.models.schemas import Intent


def _read_prompt(rel_path: str) -> str:
    prompt_path = Path(__file__).resolve().parents[1] / "prompts" / rel_path
    return prompt_path.read_text(encoding="utf-8")


@dataclass
class ChainBundle:
    query_parser_chain: Any
    response_formatter_chain: Any


def build_chains() -> ChainBundle:
    """Build LangChain components.

    Contract:
    - Uses Gemini 3.1 Flash for parsing and formatting (fast/cheap)
    - Returns chains that accept dict inputs and return structured outputs
    """

    if ChatGoogleGenerativeAI is None:
        raise RuntimeError(
            "Gemini chains are unavailable: `langchain_google_genai` couldn't be imported. "
            "Install/upgrade it (and compatible langchain packages) or run in heuristic mode."
        )

    flash = ChatGoogleGenerativeAI(
        model=settings.MODELS["query_parser"],
        temperature=0,
        google_api_key=settings.GOOGLE_API_KEY,
    )

    qp_prompt = PromptTemplate.from_template(_read_prompt("query_parser.md"))
    qp_parser = JsonOutputParser()
    query_parser_chain = qp_prompt | flash | qp_parser

    rf_prompt = PromptTemplate.from_template(_read_prompt("response_formatter.md"))
    response_formatter_chain = rf_prompt | flash

    return ChainBundle(query_parser_chain=query_parser_chain, response_formatter_chain=response_formatter_chain)


def normalize_intents(intents: list[str]) -> list[Intent]:
    out: list[Intent] = []
    for i in intents:
        try:
            out.append(Intent(i))
        except Exception:  # noqa: BLE001
            continue
    return out


def safe_json_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)
