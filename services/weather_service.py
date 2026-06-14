from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import json


@dataclass(frozen=True)
class WeatherSnapshot:
    city: str
    condition: str
    temperature: float
    humidity: int
    source: str


FALLBACK_WEATHER = WeatherSnapshot(
    city="Demo City",
    condition="Clear",
    temperature=22.0,
    humidity=55,
    source="demo",
)


def fetch_weather(city: str) -> WeatherSnapshot:
    api_key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    clean_city = city.strip() or "Seoul"

    if not api_key:
        return WeatherSnapshot(
            city=clean_city,
            condition=FALLBACK_WEATHER.condition,
            temperature=FALLBACK_WEATHER.temperature,
            humidity=FALLBACK_WEATHER.humidity,
            source="데모용으로 설정된 테스트 날씨값",
        )

    try:
        query = urlencode(
            {
                "q": clean_city,
                "appid": api_key,
                "units": "metric",
                "lang": "kr",
            }
        )
        with urlopen(
            f"https://api.openweathermap.org/data/2.5/weather?{query}",
            timeout=5,
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))

        weather = payload.get("weather", [{}])[0]
        main = payload.get("main", {})
        return WeatherSnapshot(
            city=payload.get("name", clean_city),
            condition=weather.get("main", "Clear"),
            temperature=float(main.get("temp", FALLBACK_WEATHER.temperature)),
            humidity=int(main.get("humidity", FALLBACK_WEATHER.humidity)),
            source="openweathermap",
        )
    except (OSError, URLError, json.JSONDecodeError):
        return WeatherSnapshot(
            city=clean_city,
            condition=FALLBACK_WEATHER.condition,
            temperature=FALLBACK_WEATHER.temperature,
            humidity=FALLBACK_WEATHER.humidity,
            source="demo: weather API failed",
        )


def weather_tags(snapshot: WeatherSnapshot) -> set[str]:
    tags: set[str] = set()
    condition = snapshot.condition.lower()

    if "rain" in condition or "drizzle" in condition or "thunderstorm" in condition:
        tags.add("rain")
    elif "cloud" in condition:
        tags.add("clouds")
    elif "snow" in condition:
        tags.add("cold")
    else:
        tags.add("clear")

    if snapshot.temperature >= 28:
        tags.add("hot")
    if snapshot.temperature <= 10:
        tags.add("cold")
    if snapshot.humidity >= 70:
        tags.add("humid")

    return tags
