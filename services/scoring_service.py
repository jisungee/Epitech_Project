from __future__ import annotations

from typing import Any

from services.context_service import UserContext, interpret_user_message
from services.weather_service import WeatherSnapshot, weather_tags


EVERYDAY_DEFAULT_SCORES = {
    "bibimbap": 6,
    "gimbap": 5,
    "curry_rice": 5,
    "soybean_stew": 4,
    "chicken_noodle_soup": 4,
}


def should_prioritize_everyday_defaults(context: UserContext) -> bool:
    return (
        "indecisive" in context.tags
        and context.tags <= {"indecisive"}
        and not context.preferred_food_ids
        and not context.avoided_food_ids
    )


def score_food(
    food: dict[str, Any],
    weather: WeatherSnapshot,
    context: UserContext,
    blacklist: set[str],
) -> tuple[int, list[str]]:
    food_id = str(food["id"])
    if food_id in blacklist:
        return -999, ["이미 추천했던 메뉴라 제외했어요."]
    if food_id in context.avoided_food_ids:
        return -999, ["한마디에서 제외한 메뉴라 빼두었어요."]

    reasons: list[str] = []
    score = 10
    w_tags = weather_tags(weather)
    user_tags = context.tags
    food_weather_tags = set(food.get("weather_tags", []))
    food_mood_tags = set(food.get("mood_tags", []))
    food_health_tags = set(food.get("health_tags", []))
    heaviness = int(food.get("heaviness", 2))
    spicy_level = int(food.get("spicy_level", 0))
    category = str(food.get("category", ""))

    if food_id in context.preferred_food_ids:
        score += 30
        reasons.append("한마디에 직접 언급한 메뉴라 우선 반영했어요.")

    weather_matches = w_tags & food_weather_tags
    if weather_matches:
        score += len(weather_matches) * 5
        reasons.append("오늘 날씨와 잘 맞아요.")

    mood_matches = user_tags & food_mood_tags
    if mood_matches:
        score += len(mood_matches) * 8
        reasons.append("한마디의 분위기와 잘 맞아요.")

    if "indecisive" in user_tags and heaviness <= 3 and spicy_level <= 2:
        score += 3
        reasons.append("고민될 때 무난하게 고르기 좋아요.")

    if should_prioritize_everyday_defaults(context):
        everyday_score = EVERYDAY_DEFAULT_SCORES.get(food_id, 0)
        if everyday_score:
            score += everyday_score
            reasons.append("특별한 선호가 없어 일상 점심으로 무난한 메뉴를 우선했어요.")

    if "comfort" in user_tags:
        if category in {"soup", "noodle"}:
            score += 9
            reasons.append("따뜻하거나 국물 있는 쪽으로 맞췄어요.")
        if category == "cold":
            score -= 4

    if "hot_food" in user_tags:
        if category in {"soup", "noodle"}:
            score += 12
            reasons.append("뜨겁거나 따뜻한 음식 요청에 맞췄어요.")
        if category == "rice" and heaviness >= 2:
            score += 4
        if category == "cold":
            score -= 12

    if "cold_food" in user_tags:
        if category in {"cold", "fresh", "light"}:
            score += 10
            reasons.append("차갑거나 시원한 음식 요청에 맞췄어요.")
        if category in {"soup", "noodle"} and food_id != "buckwheat_noodles":
            score -= 5

    if "tired" in user_tags and (category in {"soup", "rice", "noodle"} or heaviness >= 3):
        score += 9
        reasons.append("피곤할 때 든든하게 먹기 좋은 편이에요.")

    if "fresh" in user_tags and category in {"cold", "fresh", "light"}:
        score += 7
        reasons.append("깔끔하고 산뜻한 쪽으로 맞췄어요.")

    if "spicy_craving" in user_tags and spicy_level >= 4:
        score += 9
        reasons.append("매운맛이 당기는 흐름에 맞아요.")

    if "stress" in user_tags and spicy_level >= 4:
        score += 5
        reasons.append("스트레스 받을 때 당길 만한 자극이 있어요.")

    if "busy" in user_tags and category in {"quick", "rice", "light", "fresh"}:
        score += 5
        reasons.append("빠르게 고르기 좋은 메뉴예요.")

    if "meeting_safe" in user_tags:
        if category in {"quick", "fresh", "light"}:
            score += 9
            reasons.append("냄새나 흘림 부담이 적은 쪽이에요.")
        if food_id in {"kimchi_stew", "jjamppong", "spicy_rice_cake"} or spicy_level >= 4:
            score -= 8

    if "hangover" in user_tags:
        if category in {"soup", "noodle"}:
            score += 10
            reasons.append("해장 맥락에 맞는 따뜻한 메뉴예요.")
        if spicy_level >= 4:
            score -= 4

    if "low_appetite" in user_tags:
        if category in {"cold", "fresh", "light", "quick"}:
            score += 8
            reasons.append("입맛이 없을 때도 비교적 넘기기 쉬워요.")
        if heaviness >= 4:
            score -= 6

    if "reward" in user_tags:
        if category in {"fried", "snack", "fresh"} or "reward" in food_mood_tags:
            score += 6
            reasons.append("작은 보상처럼 느껴질 만한 메뉴예요.")

    if "rice_preference" in user_tags and category in {"rice", "quick"}:
        score += 6
        reasons.append("밥 메뉴 쪽으로 맞췄어요.")

    if "stomach_sensitive" in user_tags:
        if "avoid_if_stomach_sensitive" in food_health_tags or spicy_level >= 4:
            score -= 9
            reasons.append("속이 예민할 때는 조금 자극적일 수 있어요.")
        if "stomach_sensitive" in food_health_tags or spicy_level <= 1:
            score += 6
            reasons.append("속에 부담이 적은 편이에요.")

    if "light" in user_tags:
        score -= heaviness
        if "light_meal" in food_health_tags or category in {"light", "quick", "fresh", "cold"}:
            score += 5
            reasons.append("가볍게 먹기 좋은 메뉴예요.")

    if "hungry" in user_tags:
        score += heaviness
        reasons.append("포만감을 기대하기 좋아요.")

    if "moderate_fullness" in user_tags:
        if 2 <= heaviness <= 3:
            score += 9
            reasons.append("든든하지만 너무 무겁지 않은 선이에요.")
        if category in {"rice", "quick", "noodle"} and heaviness <= 3:
            score += 3
        if heaviness <= 1:
            score -= 2
        if heaviness >= 4:
            score -= 6

    if "avoid_spicy" in user_tags:
        score -= spicy_level * 2
        if spicy_level <= 1:
            score += 4
            reasons.append("맵지 않은 쪽으로 맞췄어요.")

    if "avoid_greasy" in user_tags:
        if category == "fried" or heaviness >= 4:
            score -= 6
        else:
            score += 2
            reasons.append("느끼하지 않은 쪽에 가까워요.")

    if "balanced" in user_tags and "balanced" in food_health_tags:
        score += 5
        reasons.append("무난하고 균형 잡힌 쪽이에요.")

    if weather.temperature >= 28 and heaviness >= 4:
        score -= 3
    if weather.temperature <= 10 and category in {"soup", "noodle"}:
        score += 3

    if not reasons:
        reasons.append("날씨 기준으로 무난하게 잘 맞아요.")

    return score, reasons


def rank_foods(
    foods: list[dict[str, Any]],
    weather: WeatherSnapshot,
    user_message: str,
    blacklist: set[str],
    limit: int = 5,
    context: UserContext | None = None,
) -> tuple[list[dict[str, Any]], UserContext]:
    resolved_context = context or interpret_user_message(user_message, foods)
    ranked = []
    for food in foods:
        score, reasons = score_food(food, weather, resolved_context, blacklist)
        if score > -100:
            food_id = str(food["id"])
            ranked.append(
                {
                    **food,
                    "score": score,
                    "rule_reasons": reasons,
                    "direct_user_request": food_id in resolved_context.preferred_food_ids,
                    "avoided_by_user": food_id in resolved_context.avoided_food_ids,
                }
            )

    return sorted(ranked, key=lambda item: item["score"], reverse=True)[:limit], resolved_context
