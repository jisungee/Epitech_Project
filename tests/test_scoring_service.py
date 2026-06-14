from __future__ import annotations

import json
import unittest
from pathlib import Path

from services.context_service import interpret_user_message_with_rules
from services.scoring_service import rank_foods
from services.weather_service import WeatherSnapshot


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "foods.json"


class ScoringServiceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with DATA_PATH.open("r", encoding="utf-8") as file:
            cls.foods = json.load(file)

    def rank_ids(self, message: str, weather: WeatherSnapshot) -> list[str]:
        context = interpret_user_message_with_rules(message, self.foods)
        ranked, _ = rank_foods(
            self.foods,
            weather,
            message,
            set(),
            limit=5,
            context=context,
        )
        return [food["id"] for food in ranked]

    def test_indecisive_default_prefers_everyday_lunch(self) -> None:
        ranked_ids = self.rank_ids(
            "아무거나",
            WeatherSnapshot("Seoul", "Clear", 22.0, 55, "test"),
        )

        self.assertEqual("bibimbap", ranked_ids[0])
        self.assertNotEqual("cold_noodles", ranked_ids[0])

    def test_hot_weather_still_keeps_cooling_options_competitive(self) -> None:
        ranked_ids = self.rank_ids(
            "아무거나",
            WeatherSnapshot("Seoul", "Clear", 31.0, 72, "test"),
        )

        self.assertIn(ranked_ids[0], {"cold_noodles", "gimbap"})
        self.assertIn("cold_noodles", ranked_ids[:3])


if __name__ == "__main__":
    unittest.main()
