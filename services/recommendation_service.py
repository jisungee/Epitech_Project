from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from services.llm_service import curate_with_llm
from services.scoring_service import rank_foods
from services.weather_service import WeatherSnapshot


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "foods.json"


def load_foods() -> list[dict[str, Any]]:
    with DATA_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def recommend_menu(
    weather: WeatherSnapshot,
    user_message: str,
    blacklist: set[str],
) -> dict[str, Any]:
    foods = load_foods()
    candidates, context = rank_foods(
        foods=foods,
        weather=weather,
        user_message=user_message,
        blacklist=blacklist,
        limit=5,
    )
    weather_summary = (
        f"{weather.city}, {weather.condition}, "
        f"{weather.temperature:.1f}도, 습도 {weather.humidity}%"
    )
    curation = curate_with_llm(
        candidates,
        weather_summary,
        user_message,
        context.summary,
    )
    selected = next(
        (food for food in candidates if food["id"] == curation.get("menu_id")),
        candidates[0] if candidates else None,
    )
    return {
        "selected": selected,
        "curation": curation,
        "candidates": candidates,
        "context": context,
    }
