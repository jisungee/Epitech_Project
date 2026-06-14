from __future__ import annotations

import json
from typing import Any

from services.ollama_service import resolve_ollama_model


def _json_from_text(value: str) -> dict[str, object] | None:
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = value.find("{")
        end = value.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        try:
            parsed = json.loads(value[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def _fallback_pick(
    candidates: list[dict[str, Any]],
    user_message: str,
    context_summary: str = "",
) -> dict[str, str]:
    food = candidates[0]
    reason = food.get("rule_reasons", ["오늘 조건에 가장 잘 맞아요."])[0]
    user_context = user_message.strip() or "딱히 정해둔 말이 없어서"
    context_text = f" 해석한 맥락은 '{context_summary}'입니다." if context_summary else ""
    return {
        "menu_id": food["id"],
        "menu_name": food["display_name"],
        "reason": f"{reason} '{user_context}'라는 한마디와 날씨를 함께 보면 괜찮은 선택입니다.{context_text}",
        "caution": "",
        "source": "rule-based fallback",
    }


def curate_with_llm(
    candidates: list[dict[str, Any]],
    weather_summary: str,
    user_message: str,
    context_summary: str,
) -> dict[str, str]:
    if not candidates:
        return {
            "menu_id": "",
            "menu_name": "추천 후보 없음",
            "reason": "조건에 맞는 메뉴 후보를 찾지 못했어요.",
            "caution": "",
            "source": "empty",
        }

    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_ollama import ChatOllama
    except ImportError:
        return _fallback_pick(candidates, user_message, context_summary)

    model_name = resolve_ollama_model()
    llm = ChatOllama(model=model_name, temperature=0.4)
    compact_candidates = [
        {
            "id": food["id"],
            "name": food["display_name"],
            "score": food["score"],
            "description": food["description"],
            "rule_reasons": food.get("rule_reasons", []),
            "direct_user_request": food.get("direct_user_request", False),
            "spicy_level": food.get("spicy_level"),
            "heaviness": food.get("heaviness"),
        }
        for food in candidates
    ]

    system = SystemMessage(
        content=(
            "You are a Korean lunch menu curator for an indecisive user. "
            "The app only uses current weather and one short user sentence. "
            "Use the supplied context_summary to understand the sentence beyond keywords. "
            "Choose exactly one menu only from the provided candidates. "
            "If no preference is clear, prioritize weather fit and an easy everyday lunch. "
            "If a candidate has direct_user_request=true, choose that candidate unless "
            "the user's sentence clearly says to avoid it. "
            "Do not invent a new menu. Return strict JSON with keys: "
            "menu_id, menu_name, reason, caution."
        )
    )
    user = HumanMessage(
        content=json.dumps(
            {
                "weather": weather_summary,
                "user_sentence": user_message,
                "context_summary": context_summary,
                "candidates": compact_candidates,
                "language": "ko",
            },
            ensure_ascii=False,
        )
    )

    try:
        response = llm.invoke([system, user])
        content = response.content if isinstance(response.content, str) else str(response.content)
        parsed = _json_from_text(content)
        if parsed is None:
            return _fallback_pick(candidates, user_message, context_summary)
        allowed_ids = {food["id"] for food in candidates}
        if parsed.get("menu_id") not in allowed_ids:
            return _fallback_pick(candidates, user_message, context_summary)
        return {
            "menu_id": str(parsed.get("menu_id", "")),
            "menu_name": str(parsed.get("menu_name", "")),
            "reason": str(parsed.get("reason", "")),
            "caution": str(parsed.get("caution", "")),
            "source": f"ollama:{model_name}",
        }
    except Exception:
        return _fallback_pick(candidates, user_message, context_summary)
