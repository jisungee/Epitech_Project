from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from services.ollama_service import OLLAMA_BASE_URL, resolve_ollama_model


MENU_ALIASES = {
    "kimchi_stew": ["김치찌개", "김치 찌개"],
    "soybean_stew": ["된장찌개", "된장 찌개"],
    "cold_noodles": ["냉면", "물냉면", "비빔냉면"],
    "bibimbap": ["비빔밥"],
    "pork_cutlet": ["돈가스", "돈까스", "포크커틀릿"],
    "rice_soup": ["국밥"],
    "salad_bowl": ["샐러드", "샐러드볼", "샐러드 볼"],
    "porridge": ["죽"],
    "sushi": ["초밥", "스시"],
    "spicy_rice_cake": ["떡볶이"],
    "chicken_noodle_soup": ["닭칼국수", "칼국수"],
    "curry_rice": ["카레", "카레라이스"],
    "jjamppong": ["짬뽕"],
    "gimbap": ["김밥"],
    "buckwheat_noodles": ["막국수"],
}

ALLOWED_CONTEXT_TAGS = {
    "indecisive",
    "tired",
    "stress",
    "light",
    "hungry",
    "fresh",
    "busy",
    "comfort",
    "hot_food",
    "cold_food",
    "stomach_sensitive",
    "balanced",
    "avoid_spicy",
    "avoid_greasy",
    "spicy_craving",
    "hangover",
    "meeting_safe",
    "low_appetite",
    "reward",
    "solo",
    "rice_preference",
    "moderate_fullness",
    "direct_food_request",
    "food_avoidance",
}

TAG_SIGNAL_LABELS = {
    "indecisive": "결정 피로",
    "tired": "피곤함",
    "stress": "스트레스",
    "light": "가벼운 식사",
    "hungry": "든든함",
    "fresh": "산뜻함",
    "busy": "빠르게 먹기",
    "comfort": "따뜻한 음식",
    "hot_food": "뜨겁거나 따뜻한 음식",
    "cold_food": "차갑거나 시원한 음식",
    "stomach_sensitive": "속 부담",
    "balanced": "건강/균형",
    "avoid_spicy": "맵지 않게",
    "avoid_greasy": "느끼함 회피",
    "spicy_craving": "매운맛 선호",
    "hangover": "해장 맥락",
    "meeting_safe": "냄새/흘림 부담 적게",
    "low_appetite": "입맛 없음",
    "reward": "작은 보상",
    "solo": "혼밥",
    "rice_preference": "밥 메뉴 선호",
    "moderate_fullness": "든든하지만 과하지 않게",
    "direct_food_request": "직접 언급한 메뉴",
    "food_avoidance": "직접 제외한 메뉴",
}


@dataclass(frozen=True)
class UserContext:
    tags: set[str] = field(default_factory=set)
    preferred_food_ids: set[str] = field(default_factory=set)
    avoided_food_ids: set[str] = field(default_factory=set)
    signals: list[str] = field(default_factory=list)
    source: str = "rules"

    @property
    def summary(self) -> str:
        if not self.signals:
            return "뚜렷한 선호가 없어 날씨와 무난함을 우선했어요."
        return " / ".join(self.signals)


def compact_text(value: str) -> str:
    return "".join(value.lower().split())


def food_aliases(food: dict[str, Any]) -> list[str]:
    return [
        str(food.get("display_name", "")),
        str(food.get("name", "")),
        str(food.get("id", "")).replace("_", " "),
        *MENU_ALIASES.get(str(food.get("id", "")), []),
    ]


def _contains_any(text: str, keywords: list[str]) -> bool:
    return any(keyword in text for keyword in keywords)


def _is_avoided_name(text: str, name: str) -> bool:
    normalized_name = compact_text(name)
    if len(normalized_name) < 2 or normalized_name not in text:
        return False

    avoid_patterns = [
        f"{normalized_name}말고",
        f"{normalized_name}빼고",
        f"{normalized_name}제외",
        f"{normalized_name}싫",
        f"{normalized_name}안먹",
        f"{normalized_name}별로",
        f"{normalized_name}는별로",
        f"{normalized_name}은별로",
    ]
    if any(pattern in text for pattern in avoid_patterns):
        return True

    name_index = text.find(normalized_name)
    nearby = text[name_index : name_index + len(normalized_name) + 8]
    return any(word in nearby for word in ["말고", "빼고", "제외", "싫", "별로"])


def infer_food_preferences(
    user_message: str,
    foods: list[dict[str, Any]],
) -> tuple[set[str], set[str]]:
    text = compact_text(user_message)
    preferred: set[str] = set()
    avoided: set[str] = set()

    for food in foods:
        food_id = str(food["id"])
        aliases = food_aliases(food)
        matched = False
        for alias in aliases:
            normalized_alias = compact_text(alias)
            if len(normalized_alias) >= 2 and normalized_alias in text:
                matched = True
                if _is_avoided_name(text, alias):
                    avoided.add(food_id)
        if matched and food_id not in avoided:
            preferred.add(food_id)

    return preferred, avoided


def interpret_user_message_with_rules(
    user_message: str,
    foods: list[dict[str, Any]],
) -> UserContext:
    text = user_message.lower()
    compact = compact_text(user_message)
    tags: set[str] = set()
    signals: list[str] = []

    def add(tag: str, signal: str) -> None:
        tags.add(tag)
        if signal not in signals:
            signals.append(signal)

    if not text.strip():
        add("indecisive", "특별한 선호 없음")

    if _contains_any(text, ["아무거나", "모르겠", "몰라", "추천", "대충", "그냥"]):
        add("indecisive", "결정 피로")

    if _contains_any(text, ["피곤", "기운", "졸림", "지침", "힘들", "tired"]):
        add("tired", "피곤함")

    if _contains_any(text, ["스트레스", "화남", "답답", "짜증", "stress"]):
        add("stress", "스트레스")

    wants_spicy = _contains_any(text, ["매운", "얼큰", "칼칼", "자극"])
    avoids_spicy = _contains_any(text, ["안 매운", "안매운", "맵지", "순한", "매운 거 말고", "매운거 말고"])
    if wants_spicy and not avoids_spicy:
        add("spicy_craving", "매운맛 선호")
    if avoids_spicy:
        add("avoid_spicy", "맵지 않게")

    moderate_words = ["무겁지", "무겁진", "무겁지는", "과하지", "부담스럽지", "너무 무겁"]

    if _contains_any(text, ["가볍", "부담", "간단", *moderate_words, "light"]):
        add("light", "가벼운 식사")

    if _contains_any(text, ["배고", "든든", "많이", "허기", "hungry"]):
        add("hungry", "든든함")

    if _contains_any(text, ["든든", "배고", "허기"]) and _contains_any(text, moderate_words):
        add("moderate_fullness", "든든하지만 과하지 않게")

    if _contains_any(text, ["상큼", "시원", "깔끔", "개운", "fresh"]):
        add("fresh", "산뜻함")

    if _contains_any(text, ["바쁨", "시간", "빨리", "후딱", "간단히", "quick"]):
        add("busy", "빠르게 먹기")

    if _contains_any(text, ["따뜻", "뜨끈", "뜨거운", "더운 음식", "국물", "위로", "몸 녹", "comfort"]):
        add("comfort", "따뜻한 comfort food")
        add("hot_food", "뜨겁거나 따뜻한 음식")

    if _contains_any(text, ["차가운", "찬 음식", "시원한 음식", "냉"]):
        add("cold_food", "차갑거나 시원한 음식")

    if _contains_any(text, ["속", "소화", "위", "더부룩", "메스꺼", "stomach"]):
        add("stomach_sensitive", "속 부담")

    if _contains_any(text, ["균형", "건강", "무난", "다이어트", "관리", "운동", "클린"]):
        add("balanced", "건강/균형")

    if _contains_any(text, ["느끼", "기름", "튀김은 별로", "튀긴 건 별로"]):
        add("avoid_greasy", "느끼함 회피")

    if _contains_any(text, ["해장", "숙취", "술", "속풀", "속 풀"]):
        add("hangover", "해장 맥락")
        add("comfort", "따뜻한 comfort food")
        add("hot_food", "뜨겁거나 따뜻한 음식")

    meeting_words = ["회의", "미팅", "수업", "발표", "면접", "데이트", "약속"]
    cleanliness_words = ["냄새", "깔끔", "묻지", "안 묻", "흘리지", "빨리"]
    if _contains_any(text, meeting_words) and _contains_any(text, cleanliness_words):
        add("meeting_safe", "냄새/흘림 부담 적게")
        add("busy", "빠르게 먹기")
        add("avoid_spicy", "맵지 않게")

    if _contains_any(text, ["입맛 없", "입맛이 없", "안 당", "먹기 싫", "넘어가는"]):
        add("low_appetite", "입맛 없음")
        add("fresh", "산뜻함")
        add("light", "가벼운 식사")

    if _contains_any(text, ["고생", "수고", "보상", "월급", "기분전환", "우울"]):
        add("reward", "작은 보상")

    if _contains_any(text, ["혼밥", "혼자"]):
        add("solo", "혼밥")
        add("busy", "빠르게 먹기")

    if _contains_any(text, ["추워", "춥다", "쌀쌀"]):
        add("comfort", "따뜻한 comfort food")
        add("hot_food", "뜨겁거나 따뜻한 음식")

    if _contains_any(text, ["더워", "덥다", "습해"]) and "더운 음식" not in text:
        add("fresh", "산뜻함")

    if "밥" in compact and not _contains_any(text, ["비빔밥", "김밥"]):
        add("rice_preference", "밥 메뉴 선호")

    preferred, avoided = infer_food_preferences(user_message, foods)
    if preferred:
        add("direct_food_request", "직접 언급한 메뉴")
    if avoided:
        add("food_avoidance", "직접 제외한 메뉴")

    return UserContext(
        tags=tags,
        preferred_food_ids=preferred,
        avoided_food_ids=avoided,
        signals=signals,
        source="rules",
    )


def _json_from_text(value: str) -> dict[str, Any] | None:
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


def _has_korean(value: str) -> bool:
    return any("가" <= char <= "힣" for char in value)


def _is_korean_signal(value: str) -> bool:
    return _has_korean(value) and not any("a" <= char.lower() <= "z" for char in value)


def _signals_from_tags(tags: set[str]) -> list[str]:
    return [
        TAG_SIGNAL_LABELS[tag]
        for tag in sorted(tags)
        if tag in TAG_SIGNAL_LABELS
    ]


def interpret_user_message_with_llm(
    user_message: str,
    foods: list[dict[str, Any]],
) -> UserContext | None:
    model = resolve_ollama_model()
    food_options = [
        {
            "id": food["id"],
            "name": food["display_name"],
            "category": food.get("category"),
            "spicy_level": food.get("spicy_level"),
            "heaviness": food.get("heaviness"),
        }
        for food in foods
    ]
    prompt = {
        "task": (
            "Interpret one Korean lunch request semantically. "
            "Do not simply match literal keywords. Infer intent, constraints, and food temperature preference. "
            "'뜨거운 음식' or '더운 음식' means the user wants hot-temperature/warm food, not hot weather."
        ),
        "language_rule": "All signals must be short Korean phrases. Do not write English in signals.",
        "allowed_tags": sorted(ALLOWED_CONTEXT_TAGS),
        "tag_meanings": {
            "hot_food": "wants hot-temperature or warm food such as soup/stew/noodles",
            "cold_food": "wants cold or refreshing food",
            "comfort": "wants warm, soothing, comforting food",
            "meeting_safe": "needs low smell, low mess, safe before meeting/class/date",
            "moderate_fullness": "wants filling but not too heavy",
        },
        "food_options": food_options,
        "user_sentence": user_message,
        "output_json_schema": {
            "tags": ["one or more allowed_tags"],
            "signals": ["short Korean phrases explaining interpreted context"],
            "preferred_food_ids": ["ids from food_options only when the user explicitly names that menu"],
            "avoided_food_ids": ["ids from food_options only when the user explicitly excludes that menu"],
        },
    }
    request = Request(
        f"{OLLAMA_BASE_URL}/api/generate",
        data=json.dumps(
            {
                "model": model,
                "prompt": json.dumps(prompt, ensure_ascii=False),
                "stream": False,
                "format": "json",
                "options": {"temperature": 0},
            },
            ensure_ascii=False,
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=18) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, URLError, json.JSONDecodeError):
        return None

    parsed = _json_from_text(str(payload.get("response", "")))
    if not parsed:
        return None

    food_ids = {str(food["id"]) for food in foods}
    tags = {
        str(tag)
        for tag in parsed.get("tags", [])
        if str(tag) in ALLOWED_CONTEXT_TAGS
    }
    raw_signals = [
        str(signal).strip()
        for signal in parsed.get("signals", [])
        if str(signal).strip() and _is_korean_signal(str(signal))
    ][:5]
    llm_preferred = {
        str(food_id)
        for food_id in parsed.get("preferred_food_ids", [])
        if str(food_id) in food_ids
    }
    llm_avoided = {
        str(food_id)
        for food_id in parsed.get("avoided_food_ids", [])
        if str(food_id) in food_ids
    }
    explicit_preferred, explicit_avoided = infer_food_preferences(user_message, foods)
    preferred = llm_preferred & explicit_preferred
    avoided = (llm_avoided & explicit_avoided) | explicit_avoided
    preferred -= avoided

    tag_signals = _signals_from_tags(tags)
    signals = list(tag_signals)
    for signal in raw_signals:
        if signal not in signals and len(signals) < 5:
            signals.append(signal)

    if not tags and not signals and not preferred and not avoided:
        return None

    return UserContext(
        tags=tags,
        preferred_food_ids=preferred,
        avoided_food_ids=avoided,
        signals=signals,
        source=f"ollama:{model}",
    )


def merge_contexts(primary: UserContext, fallback: UserContext) -> UserContext:
    signals = list(fallback.signals)
    for signal in primary.signals:
        if signal not in signals and len(signals) < 6:
            signals.append(signal)

    avoided = primary.avoided_food_ids | fallback.avoided_food_ids
    preferred = (primary.preferred_food_ids | fallback.preferred_food_ids) - avoided

    return UserContext(
        tags=primary.tags | fallback.tags,
        preferred_food_ids=preferred,
        avoided_food_ids=avoided,
        signals=signals,
        source=primary.source,
    )


def interpret_user_message(
    user_message: str,
    foods: list[dict[str, Any]],
) -> UserContext:
    fallback = interpret_user_message_with_rules(user_message, foods)
    llm_context = interpret_user_message_with_llm(user_message, foods)
    if llm_context is None:
        return fallback
    return merge_contexts(llm_context, fallback)
